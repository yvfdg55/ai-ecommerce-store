"""خدمات الشحن: تسعير خادمي بمناطق وشحن مجاني فوق حد، وإنشاء شحنة للمدفوع."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessError
from apps.core.services import audit, emit_outbox
from apps.orders.models import Order

from .models import Shipment, ShippingMethod


def quote_shipping(*, subtotal: Decimal, country: str = "EG", region: str = "") -> list[dict]:
    """تسعير كل الطرق النشطة المغطاة للمنطقة — السعر من قاعدة البيانات فقط."""
    quotes: list[dict] = []
    methods = ShippingMethod.objects.filter(is_active=True).prefetch_related("zones")
    for method in methods:
        zone = (
            method.zones.filter(country=country, region=region, is_active=True).first()
            or method.zones.filter(country=country, region="", is_active=True).first()
        )
        if zone is None and method.zones.exists():
            continue  # طريقة بمناطق محددة لا تغطي هذه الوجهة
        price = zone.price_override if zone and zone.price_override is not None else method.base_price
        free = method.free_over_amount is not None and subtotal >= method.free_over_amount
        quotes.append(
            {
                "method_id": method.id,
                "code": method.code,
                "name": method.name,
                "price": Decimal("0") if free else price,
                "is_free": free,
                "estimated_days_min": method.estimated_days_min,
                "estimated_days_max": method.estimated_days_max,
            }
        )
    return quotes


@transaction.atomic
def apply_shipping_to_order(*, order: Order, method_id: int, country: str = "EG", region: str = "") -> Shipment:
    """تثبيت رسم الشحن على الطلب وإنشاء شحنتها — مرة واحدة ولطلب مدفوع/قيد تجهيز."""
    if order.status not in {Order.STATUS_PAID, Order.STATUS_PROCESSING}:
        raise BusinessError("الشحن متاح بعد تأكيد الدفع", code="not_paid_yet", status=409)
    if hasattr(order, "shipment"):
        raise BusinessError("الشحنة موجودة مسبقًا لهذا الطلب", code="shipment_exists", status=409)
    quotes = {q["method_id"]: q for q in quote_shipping(subtotal=order.subtotal, country=country, region=region)}
    quote = quotes.get(method_id)
    if quote is None:
        raise BusinessError("طريقة شحن غير متاحة لهذه الوجهة", code="method_unavailable", status=400)
    order.shipping_total = quote["price"]
    order.grand_total = order.subtotal + order.shipping_total + order.tax_total - order.discount_total
    order.save(update_fields=["shipping_total", "grand_total", "updated_at"])
    shipment = Shipment.objects.create(order=order, method_id=method_id, cost=quote["price"])
    emit_outbox(
        aggregate_type="order",
        aggregate_id=str(order.id),
        event_type="shipment.created",
        payload={"order_id": str(order.id), "shipment_id": str(shipment.id)},
    )
    audit(
        actor_type="system",
        action="shipping.applied",
        entity_type="order",
        entity_id=str(order.id),
        metadata={"method": quote["code"], "price": str(quote["price"])},
    )
    return shipment


@transaction.atomic
def dispatch_shipment(*, shipment: Shipment, tracking_number: str, carrier: str = "", actor=None) -> Shipment:
    if shipment.status != Shipment.STATUS_PREPARING:
        raise BusinessError("الشحنة ليست في حالة تجهيز", code="invalid_shipment_state", status=409)
    shipment.tracking_number = tracking_number
    shipment.carrier = carrier
    shipment.status = Shipment.STATUS_DISPATCHED
    shipment.dispatched_at = timezone.now()
    shipment.save(update_fields=["tracking_number", "carrier", "status", "dispatched_at", "updated_at"])
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="shipment.dispatched",
        entity_type="shipment",
        entity_id=str(shipment.id),
        metadata={"tracking": tracking_number},
    )
    return shipment
