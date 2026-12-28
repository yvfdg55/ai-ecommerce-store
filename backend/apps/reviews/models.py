"""نماذج التقييمات: تقييم موثّق واحد لكل شراء، ومراجعة إشرافية."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class Review(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [(STATUS_PENDING, "قيد المراجعة"), (STATUS_APPROVED, "منشور"), (STATUS_REJECTED, "مرفوض")]

    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="reviews")
    order_item = models.OneToOneField(
        "orders.OrderItem",
        on_delete=models.CASCADE,
        related_name="review",
        null=True,
        blank=True,
        help_text="شراء موثّق يبرر التقييم — يمنع تقييمات بلا شراء",
    )
    rating = models.PositiveIntegerField()
    title = models.CharField(max_length=150, blank=True)
    body = models.TextField(blank=True)
    is_verified_purchase = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    moderated_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="reviews_moderated"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(rating__gte=1) & models.Q(rating__lte=5), name="rating_1_to_5")
        ]
        indexes = [models.Index(fields=["product", "status", "created_at"])]

    def __str__(self) -> str:
        return f"review {self.rating}/5 @{self.product_id}"
