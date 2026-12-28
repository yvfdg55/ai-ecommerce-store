"""خدمات المدفوعات — الحالة المرجعية من المزود فقط (SEC-PAY-05/06).

لا يصبح الطلب مدفوعًا إلا بـWebhook موقّع صحيح أو استعلام خادمي عن
حالة العملية لدى المزود. رد المتصفح وحده لا قيمة له.
"""

from __future__ import annotations

import hashlib
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessError, InvalidStateTransition
from apps.core.services import audit, emit_outbox
from apps.inventory.services import confirm_reservations
from apps.orders.models import Order
from apps.orders.services import transition_order
from integrations.payments import get_payment_provider

from .models import Payment, PaymentTransaction, Refund, WebhookEvent


@transaction.atomic
def initiate_payment(*, order: Order, actor, idempotency_key: str) -> Payment:
    """بدء دفع لطلب بانتظار الدفع — بمفتاح عدم تكرار فريد على مستوى قاعدة البيانات."""
    existing = Payment.objects.filter(idempotency_key=idempotency_key).first()
    if existing is not None:
        if existing.order_id != order.id:
            raise BusinessError("مفتاح الدفع مستخدم لطلب آخر", code="idempotency_conflict", status=409)
        return existing  # إعادة النتيجة الأولى — بلا عملية ثانية عند المزود
    if order.status != Order.STATUS_PENDING:
        raise InvalidStateTransition("الدفع متاح فقط لطلبات بانتظار الدفع")
    provider = get_payment_provider()
    charge = provider.create_charge(
        amount=str(order.grand_total),
        currency=order.currency,
        idempotency_key=idempotency_key,
        metadata={"order_id": str(order.id)},
    )
    payment = Payment.objects.create(
        order=order,
        provider=provider.name,
        provider_payment_id=charge.provider_payment_id,
        amount=order.grand_total,
        currency=order.currency,
        status=Payment.STATUS_PENDING,
        idempotency_key=idempotency_key,
        checkout_url=charge.checkout_url,
        created_by=actor,
    )
    PaymentTransaction.objects.create(
        payment=payment,
        event_type="charge.created",
        amount=payment.amount,
        status_snapshot=charge.status,
        raw_status=charge.status,
    )
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="payment.initiated",
        entity_type="payment",
        entity_id=str(payment.id),
        metadata={"order": str(order.id)},
    )
    return payment


def verify_webhook_signature(provider_name: str, payload: bytes, signature: str) -> bool:
    provider = get_payment_provider()
    if provider.name != provider_name:
        return False
    return provider.verify_signature(payload=payload, signature=signature)


def process_webhook_event(*, provider_name: str, event: dict, payload_bytes: bytes, signature: str) -> WebhookEvent:
    """معالجة حدث Webhook: توقيع ← تسجيل ← منع تكرار ← أثر ذرّي واحد.

    التسجيل في معاملة فرعية مستقلة: فشل قيد التكرار لا يكسر المعاملة
    الخارجية فيبقى الأثر مرة واحدة بالضبط.
    """
    event_id = str(event.get("id", ""))
    event_type = str(event.get("type", ""))
    payload_hash = hashlib.sha256(payload_bytes).hexdigest()
    signature_valid = verify_webhook_signature(provider_name, payload_bytes, signature)
    # فحص مسبق لوجود الحدث: إعادة الإرسال لا تُكرر الأثر (SEC-PAY-04).
    # القيد الفريد على (provider, event_id) يبقى شبكة أمان أخيرة ضد السباق.
    existing = WebhookEvent.objects.filter(provider=provider_name, provider_event_id=event_id).first()
    if existing is not None:
        existing.processing_notes = "duplicate_delivery_ignored"
        existing.save(update_fields=["processing_notes", "updated_at"])
        return existing
    record = WebhookEvent.objects.create(
        provider=provider_name,
        provider_event_id=event_id,
        event_type=event_type,
        payload_hash=payload_hash,
        signature_valid=signature_valid,
    )
    if not signature_valid:
        record.processing_notes = "invalid_signature_rejected"
        record.save(update_fields=["processing_notes", "updated_at"])
        audit(actor_type="payment", action="webhook.invalid_signature", entity_type="webhook", entity_id=event_id)
        return record
    with transaction.atomic():
        if event_type == "charge.succeeded":
            _apply_charge_succeeded(event)
        elif event_type == "charge.failed":
            _apply_charge_failed(event)
        else:
            record.processing_notes = "unhandled_type"
            record.save(update_fields=["processing_notes", "updated_at"])
            return record
        record.processed = True
        record.save(update_fields=["processed", "updated_at"])
    return record


def _find_payment(event: dict) -> Payment:
    data = event.get("data") or {}
    provider_payment_id = str(data.get("payment_id", ""))
    payment = Payment.objects.filter(provider_payment_id=provider_payment_id).first()
    if payment is None:
        raise BusinessError("دفعة غير معروفة في حدث المزود", code="unknown_payment", status=404)
    return payment


@transaction.atomic
def _apply_charge_succeeded(event: dict) -> None:
    payment = _find_payment(event)
    if payment.status == Payment.STATUS_SUCCEEDED:
        return  # سبق تأكيدها — بلا أثر ثانٍ
    PaymentTransaction.objects.create(
        payment=payment,
        provider_event_id=str(event.get("id", "")),
        event_type="charge.succeeded",
        amount=Decimal(str((event.get("data") or {}).get("amount", payment.amount))),
        status_snapshot="succeeded",
        raw_status="succeeded",
    )
    payment.status = Payment.STATUS_SUCCEEDED
    payment.paid_at = timezone.now()
    payment.failure_reason = ""
    payment.save(update_fields=["status", "paid_at", "failure_reason", "updated_at"])
    # تأكيد حجز المخزون ونقل الطلب لمدفوع في المعاملة نفسها
    confirm_reservations(reference_type="order", reference_id=str(payment.order_id))
    transition_order(order=payment.order, to_status=Order.STATUS_PAID, actor=None, reason="تأكيد دفع من المزود")
    emit_outbox(
        aggregate_type="payment",
        aggregate_id=str(payment.id),
        event_type="payment.succeeded",
        payload={"payment_id": str(payment.id), "order_id": str(payment.order_id)},
    )
    audit(
        actor_type="payment",
        action="payment.succeeded",
        entity_type="payment",
        entity_id=str(payment.id),
        metadata={"order": str(payment.order_id)},
    )


@transaction.atomic
def _apply_charge_failed(event: dict) -> None:
    payment = _find_payment(event)
    if payment.status == Payment.STATUS_SUCCEEDED:
        return  # نجاح سابق أقوى — لا تراجع بحدث متأخر
    PaymentTransaction.objects.create(
        payment=payment,
        provider_event_id=str(event.get("id", "")),
        event_type="charge.failed",
        amount=payment.amount,
        status_snapshot="failed",
        raw_status=str((event.get("data") or {}).get("failure_reason", "failed")),
    )
    if payment.status != Payment.STATUS_FAILED:
        payment.status = Payment.STATUS_FAILED
        payment.failure_reason = str((event.get("data") or {}).get("failure_reason", "فشل الدفع"))[:255]
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
    audit(
        actor_type="payment",
        action="payment.failed",
        entity_type="payment",
        entity_id=str(payment.id),
        metadata={"order": str(payment.order_id)},
    )


@transaction.atomic
def request_refund(*, payment: Payment, amount: Decimal, actor, reason: str = "") -> Refund:
    """طلب استرداد — لا يُنفَّذ إلا بموافقة المدير المالي (فصل مهام)."""
    if payment.status != Payment.STATUS_SUCCEEDED:
        raise InvalidStateTransition("الاسترداد متاح فقط لدفعة ناجحة")
    if amount <= 0 or amount > payment.amount:
        raise BusinessError("مبلغ استرداد غير صالح", code="invalid_refund_amount")
    refund = Refund.objects.create(
        payment=payment, amount=amount, reason=reason, requested_by=actor, status=Refund.STATUS_REQUESTED
    )
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="refund.requested",
        entity_type="refund",
        entity_id=str(refund.id),
        metadata={"amount": str(amount)},
    )
    return refund


@transaction.atomic
def decide_refund(*, refund: Refund, approve: bool, actor) -> Refund:
    """اعتماد/رفض الاسترداد من المدير المالي؛ الاعتماد ينفّذ لدى المزود فورًا."""
    if refund.status != Refund.STATUS_REQUESTED:
        raise InvalidStateTransition("قرار الاسترداد سبق اتخاذه")
    refund.decided_by = actor
    if not approve:
        refund.status = Refund.STATUS_REJECTED
        refund.save(update_fields=["status", "decided_by", "updated_at"])
        audit(
            actor_type="user",
            actor_id=str(actor.id),
            action="refund.rejected",
            entity_type="refund",
            entity_id=str(refund.id),
        )
        return refund
    provider = get_payment_provider()
    refund.provider_refund_id = provider.create_refund(
        provider_payment_id=refund.payment.provider_payment_id,
        amount=str(refund.amount),
        idempotency_key=f"refund-{refund.id}",
    )
    refund.status = Refund.STATUS_PROCESSED
    refund.save(update_fields=["status", "decided_by", "provider_refund_id", "updated_at"])
    audit(
        actor_type="user",
        actor_id=str(actor.id),
        action="refund.processed",
        entity_type="refund",
        entity_id=str(refund.id),
        metadata={"amount": str(refund.amount)},
    )
    return refund
