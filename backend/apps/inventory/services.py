"""خدمات المخزون — كل عملية داخل معاملة مع قفل صفوف (SEC-DB-01).

ترتيب قفل الصفوف ثابت (variant_id تصاعديًا) لمنع Deadlock عند الحجز المتعدد.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessError, InsufficientStock, InvalidStateTransition
from apps.core.services import audit, emit_outbox

from .models import StockLevel, StockMovement, StockReservation

RESERVATION_TTL_MINUTES = 30


def _lock_level(variant_id: int) -> StockLevel:
    """قفل صف المستوى — ينشئه فارغًا عند غيابه داخل المعاملة نفسها."""
    level, _created = StockLevel.objects.select_for_update().get_or_create(
        variant_id=variant_id, defaults={"quantity_available": 0, "quantity_reserved": 0}
    )
    if _created:
        # إعادة جلب بقفل لتوحيد المسار
        level = StockLevel.objects.select_for_update().get(pk=level.pk)
    return level


def _record_movement(
    *,
    level: StockLevel,
    movement_type: str,
    delta: int,
    reference_type: str,
    reference_id: str,
    reason: str,
    actor=None,
) -> StockMovement:
    level.version += 1
    level.save(update_fields=["quantity_available", "quantity_reserved", "version", "updated_at"])
    return StockMovement.objects.create(
        variant=level.variant,
        movement_type=movement_type,
        quantity_delta=delta,
        balance_available_after=level.quantity_available,
        balance_reserved_after=level.quantity_reserved,
        reference_type=reference_type,
        reference_id=str(reference_id),
        reason=reason,
        created_by=actor,
    )


def get_availability(variant_id: int) -> int:
    level = StockLevel.objects.filter(variant_id=variant_id).first()
    return level.quantity_available if level else 0


@transaction.atomic
def adjust_stock(
    *, variant_id: int, delta: int, reason: str, actor=None, reference_type: str = "manual", reference_id: str = ""
) -> StockMovement:
    """تسوية يدوية/إدخال/إخراج بصلاحية مسؤول مخزون (تُفحص في العرض)."""
    if delta == 0:
        raise BusinessError("كمية التسوية لا يمكن أن تكون صفرًا", code="zero_adjustment")
    level = _lock_level(variant_id)
    new_available = level.quantity_available + delta
    if new_available < 0:
        raise InsufficientStock("التسوية ستجعل المخزون المتاح سالبًا")
    level.quantity_available = new_available
    movement = _record_movement(
        level=level,
        movement_type=StockMovement.TYPE_ADJUST if delta else StockMovement.TYPE_IN,
        delta=delta,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
        actor=actor,
    )
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="stock.adjusted",
        entity_type="variant",
        entity_id=str(variant_id),
        metadata={"delta": delta, "reason": reason},
    )
    emit_outbox(
        aggregate_type="variant",
        aggregate_id=str(variant_id),
        event_type="stock.adjusted",
        payload={"variant_id": variant_id, "delta": delta},
    )
    return movement


@transaction.atomic
def reserve_stock(*, items: list[dict], reference_type: str, reference_id: str) -> list[StockReservation]:
    """حجز ذرّي متعدد — الكل أو لا شيء. items: [{variant_id, quantity}]."""
    if not items:
        raise BusinessError("لا عناصر للحجز", code="empty_reservation")
    # دمج المكررات وترتيب القفل تصاعديًا لمنع Deadlock
    merged: dict[int, int] = {}
    for item in items:
        qty = int(item["quantity"])
        if qty <= 0:
            raise BusinessError("الكمية يجب أن تكون موجبة", code="invalid_quantity")
        merged[int(item["variant_id"])] = merged.get(int(item["variant_id"]), 0) + qty
    reservations: list[StockReservation] = []
    expires = timezone.now() + timedelta(minutes=RESERVATION_TTL_MINUTES)
    for variant_id in sorted(merged):
        qty = merged[variant_id]
        level = _lock_level(variant_id)
        if level.quantity_available < qty:
            raise InsufficientStock(f"المخزون غير كافٍ للمتغير {variant_id}")
        level.quantity_available -= qty
        level.quantity_reserved += qty
        _record_movement(
            level=level,
            movement_type=StockMovement.TYPE_RESERVE,
            delta=-qty,
            reference_type=reference_type,
            reference_id=reference_id,
            reason="حجز",
        )
        reservations.append(
            StockReservation.objects.create(
                variant_id=variant_id,
                quantity=qty,
                status=StockReservation.STATUS_ACTIVE,
                reference_type=reference_type,
                reference_id=str(reference_id),
                expires_at=expires,
            )
        )
    emit_outbox(
        aggregate_type=reference_type,
        aggregate_id=str(reference_id),
        event_type="stock.reserved",
        payload={"reference_id": str(reference_id), "count": len(reservations)},
    )
    return reservations


@transaction.atomic
def confirm_reservations(*, reference_type: str, reference_id: str) -> list[StockReservation]:
    """تأكيد الحجوزات (دفع ناجح): المحجوز يخرج نهائيًا من المخزون."""
    reservations = list(
        StockReservation.objects.filter(
            reference_type=reference_type, reference_id=str(reference_id), status=StockReservation.STATUS_ACTIVE
        ).select_related("variant")
    )
    if not reservations:
        raise InvalidStateTransition("لا حجوزات نشطة للتأكيد")
    for reservation in reservations:
        level = _lock_level(reservation.variant_id)
        if level.quantity_reserved < reservation.quantity:
            raise BusinessError("رصيد محجوز غير كافٍ للتأكيد", code="reservation_mismatch")
        level.quantity_reserved -= reservation.quantity
        _record_movement(
            level=level,
            movement_type=StockMovement.TYPE_OUT,
            delta=-reservation.quantity,
            reference_type=reference_type,
            reference_id=str(reference_id),
            reason="تأكيد حجز (بيع)",
        )
        reservation.status = StockReservation.STATUS_CONFIRMED
        reservation.save(update_fields=["status", "updated_at"])
    return reservations


@transaction.atomic
def release_reservations(*, reference_type: str, reference_id: str, reason: str = "تحرير") -> int:
    """تحرير الحجوزات النشطة وإعادتها للمتاح (إلغاء/انتهاء)."""
    reservations = list(
        StockReservation.objects.filter(
            reference_type=reference_type, reference_id=str(reference_id), status=StockReservation.STATUS_ACTIVE
        )
    )
    for reservation in reservations:
        level = _lock_level(reservation.variant_id)
        level.quantity_reserved = max(0, level.quantity_reserved - reservation.quantity)
        level.quantity_available += reservation.quantity
        _record_movement(
            level=level,
            movement_type=StockMovement.TYPE_RELEASE,
            delta=reservation.quantity,
            reference_type=reference_type,
            reference_id=str(reference_id),
            reason=reason,
        )
        reservation.status = StockReservation.STATUS_RELEASED
        reservation.save(update_fields=["status", "updated_at"])
    return len(reservations)


@transaction.atomic
def expire_stale_reservations(limit: int = 200) -> int:
    """تحرير الحجوزات المنتهية — تُستدعى دوريًا من Celery."""
    now = timezone.now()
    stale = list(
        StockReservation.objects.filter(status=StockReservation.STATUS_ACTIVE, expires_at__lt=now).order_by(
            "expires_at"
        )[:limit]
    )
    for reservation in stale:
        level = _lock_level(reservation.variant_id)
        level.quantity_reserved = max(0, level.quantity_reserved - reservation.quantity)
        level.quantity_available += reservation.quantity
        _record_movement(
            level=level,
            movement_type=StockMovement.TYPE_RELEASE,
            delta=reservation.quantity,
            reference_type=reservation.reference_type,
            reference_id=reservation.reference_id,
            reason="انتهاء الحجز",
        )
        reservation.status = StockReservation.STATUS_EXPIRED
        reservation.save(update_fields=["status", "updated_at"])
    return len(stale)
