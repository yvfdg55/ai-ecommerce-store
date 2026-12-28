"""خدمات التسويق: تحقق كوبون وحساب خصم خادمي، وحملات بموافقة بشرية."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessError
from apps.core.services import audit

from .models import Coupon, CouponRedemption


def validate_coupon(*, code: str, user, subtotal: Decimal) -> Coupon:
    coupon = Coupon.objects.filter(code__iexact=code.strip()).first()
    if coupon is None or not coupon.is_active:
        raise BusinessError("كوبون غير صالح", code="invalid_coupon", status=400)
    now = timezone.now()
    if coupon.starts_at and coupon.starts_at > now:
        raise BusinessError("الكوبون لم يبدأ بعد", code="coupon_not_started", status=400)
    if coupon.ends_at and coupon.ends_at < now:
        raise BusinessError("الكوبون منتهٍ", code="coupon_expired", status=400)
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise BusinessError("نفدت مرات استخدام الكوبون", code="coupon_exhausted", status=400)
    if subtotal < coupon.min_order_amount:
        raise BusinessError("المبلغ دون الحد الأدنى للكوبون", code="below_min_order", status=400)
    user_redemptions = CouponRedemption.objects.filter(coupon=coupon, user=user, order__isnull=False).count()
    if user_redemptions >= coupon.per_user_limit:
        raise BusinessError("بلغت حد استخدامك لهذا الكوبون", code="per_user_limit", status=400)
    return coupon


def compute_discount(coupon: Coupon, subtotal: Decimal) -> Decimal:
    if coupon.discount_type == "percent":
        discount = subtotal * coupon.discount_value / Decimal("100")
    else:
        discount = coupon.discount_value
    if coupon.max_discount_amount is not None:
        discount = min(discount, coupon.max_discount_amount)
    return max(Decimal("0"), min(discount, subtotal))


@transaction.atomic
def redeem_coupon(*, coupon: Coupon, user, order, discount_amount: Decimal) -> CouponRedemption:
    """استهلاك الكوبون على طلب محدد — مرة واحدة لكل طلب (قيد فريد)."""
    redemption = CouponRedemption.objects.create(coupon=coupon, user=user, order=order, discount_amount=discount_amount)
    Coupon.objects.filter(pk=coupon.pk).update(used_count=coupon.used_count + 1)
    audit(
        actor_type="user",
        actor_id=str(user.id),
        action="coupon.redeemed",
        entity_type="coupon",
        entity_id=str(coupon.id),
        metadata={"order": str(order.id), "discount": str(discount_amount)},
    )
    return redemption
