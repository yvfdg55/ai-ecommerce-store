"""خدمات التحليلات: تسجيل أحداث منقّاة وتقارير مجمّعة بصلاحيات."""

from __future__ import annotations

import hashlib

from django.db.models import Count, Sum
from django.utils import timezone

from apps.orders.models import Order

from .models import UserEvent

# مفاتيح مسموح بها فقط في بيانات الحدث — أي سرية تُرمى صامتة هنا
ALLOWED_METADATA_KEYS = {"source", "position", "quantity", "referrer_host"}


def _sanitize(metadata: dict | None) -> dict:
    return {k: v for k, v in (metadata or {}).items() if k in ALLOWED_METADATA_KEYS}


def record_event(
    *,
    event_type: str,
    user=None,
    session_key: str = "",
    product_id=None,
    variant_id=None,
    search_query: str = "",
    metadata: dict | None = None,
) -> UserEvent:
    query_hash = hashlib.sha256(search_query.encode()).hexdigest() if search_query else ""
    return UserEvent.objects.create(
        event_type=event_type,
        user=user,
        session_key=session_key[:64],
        product_id=product_id,
        variant_id=variant_id,
        search_query_hash=query_hash,
        metadata=_sanitize(metadata),
    )


def sales_summary(*, days: int = 30) -> dict:
    """ملخص مبيعات مجمّع — أرقام فقط بلا بيانات عملاء."""
    since = timezone.now() - timezone.timedelta(days=days)
    paid = Order.objects.filter(placed_at__gte=since).exclude(status__in={"pending_payment", "cancelled"})
    agg = paid.aggregate(revenue=Sum("grand_total"), orders=Count("id", distinct=True))
    return {
        "days": days,
        "revenue": agg["revenue"],
        "orders": agg["orders"],
        "by_status": dict(paid.values_list("status").annotate(n=Count("id")).values_list("status", "n")),
    }


def top_products(*, limit: int = 10):
    from apps.orders.models import OrderItem

    return list(
        OrderItem.objects.exclude(order__status__in={"pending_payment", "cancelled"})
        .values("variant__product_id", "product_name_snapshot")
        .annotate(units=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-units")[:limit]
    )
