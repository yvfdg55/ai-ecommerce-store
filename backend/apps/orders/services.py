"""خدمات الطلبات: إنشاء ذرّي مع حجز مخزون وعدم تكرار، وانتقالات حالات محكومة.

معاملة الإنشاء الواحدة: حجز مخزون + طلب وسطور وعناوين مجمّدة + Outbox.
أي فشل يلغي الكل — لا طلب بلا حجز ولا حجز بلا طلب.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.cart.models import Cart
from apps.core.exceptions import BusinessError, InvalidStateTransition
from apps.core.models import IdempotencyKey
from apps.core.services import (
    audit,
    complete_idempotent,
    emit_outbox,
    get_or_create_idempotent,
)
from apps.inventory.services import release_reservations, reserve_stock

from .models import ORDER_TRANSITIONS, Order, OrderItem, OrderStatusHistory


def _address_snapshot(address) -> dict:
    if address is None:
        return {}
    return {
        "recipient_name": address.recipient_name,
        "phone": address.phone,
        "country": address.country,
        "city": address.city,
        "area": address.area,
        "street": address.street,
        "building": address.building,
        "apartment": address.apartment,
    }


def _new_order_number() -> str:
    stamp = timezone.now().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"ORD-{stamp}-{suffix}"


@transaction.atomic
def create_order_from_cart(
    *, user, cart: Cart, shipping_address, idempotency_key: str, billing_address=None, notes: str = ""
) -> Order:
    """إنشاء طلب من السلة مع عدم تكرار صارم (SEC-DB-04).

    إعادة نفس المفتاح بنفس المحتوى تعيد الطلب الأول دون أثر ثانٍ.
    إعادة المفتاح بمحتوى مختلف مرفوضة.
    """
    # فحص عدم التكرار أولًا بالمفتاح وحده: إعادة المحاولة بعد تفريغ السلة
    # (نتيجة الشبكة المفقودة) يجب أن تعيد الطلب الأول لا خطأ سلة فارغة.
    existing = IdempotencyKey.objects.filter(key=idempotency_key, scope="orders.create").first()
    if existing is not None and existing.result_type == "order" and existing.result_id:
        return Order.objects.get(pk=existing.result_id)
    items = list(cart.items.select_related("variant", "variant__product"))
    if not items:
        raise BusinessError("السلة فارغة", code="empty_cart")
    payload = {
        "user_id": user.id,
        "items": sorted([(i.variant_id, i.quantity) for i in items]),
        "shipping_address_id": shipping_address.id if shipping_address else None,
    }
    record, created = get_or_create_idempotent(scope="orders.create", key=idempotency_key, payload=payload)
    if not created:
        if record.result_type == "order" and record.result_id:
            return Order.objects.get(pk=record.result_id)  # النتيجة الأولى — بلا تكرار
        raise BusinessError("طلب سابق بنفس المفتاح قيد المعالجة", code="idempotency_pending", status=409)

    subtotal = sum((i.variant.price * i.quantity for i in items), Decimal("0"))
    order = Order.objects.create(
        order_number=_new_order_number(),
        user=user,
        status=Order.STATUS_PENDING,
        shipping_address_snapshot=_address_snapshot(shipping_address),
        billing_address_snapshot=_address_snapshot(billing_address or shipping_address),
        subtotal=subtotal,
        grand_total=subtotal,  # الشحن/الضريبة/الخصم تُحسب في مراحلها دون تعديل السطور
        notes=notes,
        idempotency_key=idempotency_key,
    )
    for item in items:
        OrderItem.objects.create(
            order=order,
            variant=item.variant,
            product_name_snapshot=item.variant.product.name,
            variant_sku_snapshot=item.variant.sku,
            unit_price=item.variant.price,
            quantity=item.quantity,
            line_total=item.variant.price * item.quantity,
        )
    # حجز المخزون داخل المعاملة نفسها — فشله يلغي الطلب كله
    reserve_stock(
        items=[{"variant_id": i.variant_id, "quantity": i.quantity} for i in items],
        reference_type="order",
        reference_id=str(order.id),
    )
    OrderStatusHistory.objects.create(order=order, from_status="", to_status=Order.STATUS_PENDING, changed_by=user)
    emit_outbox(
        aggregate_type="order",
        aggregate_id=str(order.id),
        event_type="order.created",
        payload={"order_id": str(order.id), "order_number": order.order_number, "total": str(order.grand_total)},
    )
    audit(
        actor_type="user",
        actor_id=str(user.id),
        action="order.created",
        entity_type="order",
        entity_id=str(order.id),
        metadata={"number": order.order_number},
    )
    complete_idempotent(record, result_type="order", result_id=str(order.id))
    # السلة تُفرَّغ بعد نجاح الطلب داخل المعاملة نفسها
    cart.items.all().delete()
    return order


@transaction.atomic
def transition_order(*, order: Order, to_status: str, actor, reason: str = "") -> Order:
    """انتقال حالة محكوم بآلة الحالات — غير المسموح مرفوض ومُسجَّل."""
    allowed = ORDER_TRANSITIONS.get(order.status, [])
    if to_status not in allowed:
        audit(
            actor_type="user",
            actor_id=str(getattr(actor, "id", "")),
            action="order.invalid_transition",
            entity_type="order",
            entity_id=str(order.id),
            metadata={"from": order.status, "to": to_status},
        )
        raise InvalidStateTransition(f"لا يمكن الانتقال من {order.status} إلى {to_status}")
    from_status = order.status
    order.status = to_status
    updates = ["status", "updated_at"]
    if to_status == Order.STATUS_CANCELLED:
        order.cancelled_at = timezone.now()
        order.cancellation_reason = reason
        updates += ["cancelled_at", "cancellation_reason"]
        # إلغاء قبل التأكيد يحرر الحجز؛ بعد التأكيد تُعالج الإعادة في مرحلة الدفع/الإرجاع
        release_reservations(reference_type="order", reference_id=str(order.id), reason="إلغاء طلب")
    if to_status == Order.STATUS_PAID and not order.paid_at:
        order.paid_at = timezone.now()
        updates.append("paid_at")
    order.save(update_fields=updates)
    OrderStatusHistory.objects.create(
        order=order, from_status=from_status, to_status=to_status, changed_by=actor, reason=reason
    )
    emit_outbox(
        aggregate_type="order",
        aggregate_id=str(order.id),
        event_type=f"order.{to_status}",
        payload={"order_id": str(order.id), "from": from_status, "to": to_status},
    )
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="order.status_changed",
        entity_type="order",
        entity_id=str(order.id),
        metadata={"from": from_status, "to": to_status},
    )
    return order


def user_orders(user):
    return Order.objects.filter(user=user).prefetch_related("items")
