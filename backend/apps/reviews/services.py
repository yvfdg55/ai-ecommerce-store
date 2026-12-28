"""خدمات التقييمات: شراء موثّق إلزامي، وإشراف قبل النشر."""

from __future__ import annotations

from django.db import transaction

from apps.core.exceptions import BusinessError
from apps.core.services import audit
from apps.orders.models import OrderItem

from .models import Review


@transaction.atomic
def create_review(*, user, product_id: int, rating: int, title: str = "", body: str = "") -> Review:
    """تقييم فقط لمن اشترى المنتج فعلًا (سطر طلب مدفوع/مكتمل) — مرة واحدة لكل شراء."""
    if rating < 1 or rating > 5:
        raise BusinessError("التقييم بين ١ و٥", code="invalid_rating")
    item = (
        OrderItem.objects.select_related("order")
        .filter(variant__product_id=product_id, order__user=user, review__isnull=True)
        .exclude(order__status__in={"pending_payment", "cancelled"})
        .order_by("-created_at")
        .first()
    )
    if item is None:
        raise BusinessError("التقييم متاح فقط لمشترٍ موثّق لهذا المنتج", code="not_verified_purchase", status=403)
    review = Review.objects.create(
        product_id=product_id,
        user=user,
        order_item=item,
        rating=rating,
        title=title[:150],
        body=body,
        is_verified_purchase=True,
        status=Review.STATUS_PENDING,
    )
    audit(
        actor_type="user",
        actor_id=str(user.id),
        action="review.created",
        entity_type="review",
        entity_id=str(review.id),
    )
    return review


@transaction.atomic
def moderate_review(*, review: Review, approve: bool, actor) -> Review:
    review.status = Review.STATUS_APPROVED if approve else Review.STATUS_REJECTED
    review.moderated_by = actor
    review.save(update_fields=["status", "moderated_by", "updated_at"])
    audit(
        actor_type="user",
        actor_id=str(actor.id),
        action="review.moderated",
        entity_type="review",
        entity_id=str(review.id),
        metadata={"approved": approve},
    )
    return review


def product_rating_summary(product_id: int) -> dict:
    from django.db.models import Avg, Count

    agg = Review.objects.filter(product_id=product_id, status=Review.STATUS_APPROVED).aggregate(
        average=Avg("rating"), count=Count("id")
    )
    return {"average": agg["average"], "count": agg["count"]}
