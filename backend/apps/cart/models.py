"""نماذج السلة: سلة نشطة واحدة لكل مستخدم وقيد فريد جزئي."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class Cart(TimeStampedModel):
    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="cart", null=True, blank=True)
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_active=True) & models.Q(user__isnull=False),
                name="unique_active_cart_per_user",
            )
        ]

    def __str__(self) -> str:
        return f"cart:{self.user_id or self.session_key}"

    @property
    def total_items(self) -> int:
        return sum(item.quantity for item in self.items.all())


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="unique_cart_variant"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="cart_qty_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.variant.sku} x{self.quantity}"

    @property
    def line_total(self):
        return self.variant.price * self.quantity
