"""نماذج الطلبات: طلب بعناوين مجمّدة وسطور بسعر وقت الشراء وحالات محكومة."""

from __future__ import annotations

import uuid

from django.db import models

from apps.core.models import TimeStampedModel

# آلة حالات الطلب — الانتقالات تُفرض على الخادم في services.py فقط
ORDER_TRANSITIONS: dict[str, list[str]] = {
    "pending_payment": ["paid", "cancelled"],
    "paid": ["processing", "cancelled"],
    "processing": ["shipped", "cancelled"],
    "shipped": ["delivered"],
    "delivered": ["returned", "completed"],
    "completed": [],
    "cancelled": [],
    "returned": [],
}


class Order(TimeStampedModel):
    STATUS_PENDING = "pending_payment"
    STATUS_PAID = "paid"
    STATUS_PROCESSING = "processing"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"
    STATUS_RETURNED = "returned"
    STATUS_CHOICES = [
        (STATUS_PENDING, "بانتظار الدفع"),
        (STATUS_PAID, "مدفوع"),
        (STATUS_PROCESSING, "قيد التجهيز"),
        (STATUS_SHIPPED, "تم الشحن"),
        (STATUS_DELIVERED, "تم التوصيل"),
        (STATUS_COMPLETED, "مكتمل"),
        (STATUS_CANCELLED, "ملغي"),
        (STATUS_RETURNED, "مُرتجع"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_number = models.CharField(max_length=24, unique=True, db_index=True)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    # عناوين مجمّدة وقت الإنشاء — لا تتغير بتعديل عنوان المستخدم لاحقًا
    shipping_address_snapshot = models.JSONField(default=dict)
    billing_address_snapshot = models.JSONField(default=dict)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="EGP")
    coupon_code = models.CharField(max_length=32, blank=True)
    notes = models.TextField(blank=True)
    placed_at = models.DateTimeField(auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)
    idempotency_key = models.CharField(max_length=128, blank=True, db_index=True)

    class Meta:
        ordering = ["-placed_at"]
        indexes = [models.Index(fields=["user", "placed_at"]), models.Index(fields=["status", "placed_at"])]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.status})"

    @property
    def owner(self):
        return self.user


class OrderItem(TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="order_items")
    product_name_snapshot = models.CharField(max_length=200)
    variant_sku_snapshot = models.CharField(max_length=64)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)  # سعر وقت الشراء
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="order_item_qty_positive"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="order_item_price_nonnegative"),
        ]

    def __str__(self) -> str:
        return f"{self.variant_sku_snapshot} x{self.quantity}"


class OrderStatusHistory(TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_status_changes"
    )
    reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.from_status} -> {self.to_status}"
