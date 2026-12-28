"""نماذج التسويق: كوبونات بحدود استخدام وحملات تواصل."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class Coupon(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True, db_index=True)
    description = models.CharField(max_length=255, blank=True)
    discount_type = models.CharField(
        max_length=16, choices=[("percent", "نسبة"), ("fixed", "مبلغ ثابت")], default="percent"
    )
    discount_value = models.DecimalField(max_digits=12, decimal_places=2)
    min_order_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    max_discount_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    used_count = models.PositiveIntegerField(default=0)
    per_user_limit = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class CouponRedemption(TimeStampedModel):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name="redemptions")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="coupon_redemptions")
    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="coupon_redemption",
        null=True,
        blank=True,
    )
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["coupon", "order"], condition=models.Q(order__isnull=False), name="unique_coupon_per_order"
            )
        ]

    def __str__(self) -> str:
        return f"{self.coupon.code} -> order:{self.order_id}"


class Campaign(TimeStampedModel):
    name = models.CharField(max_length=150)
    channel = models.CharField(max_length=16, default="email")
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    status = models.CharField(
        max_length=16,
        choices=[("draft", "مسودة"), ("scheduled", "مجدولة"), ("sent", "أُرسلت"), ("cancelled", "ملغاة")],
        default="draft",
        db_index=True,
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="campaigns_created"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name
