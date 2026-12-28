"""نماذج المخزون: مستوى متاح/محجوز، حركات إلحاقية، حجوزات مؤقتة.

الحركات Append-Only: لا تُعدَّل ولا تُحذف من التطبيق (SEC-DB-08).
"""

from __future__ import annotations

import uuid

from django.db import models

from apps.core.models import TimeStampedModel


class StockLevel(TimeStampedModel):
    variant = models.OneToOneField("catalog.ProductVariant", on_delete=models.CASCADE, related_name="stock_level")
    quantity_available = models.PositiveIntegerField(default=0)
    quantity_reserved = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    version = models.PositiveIntegerField(default=0)  # قفل متفائل إضافي فوق قفل الصف

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity_available__gte=0), name="stock_available_nonnegative"),
            models.CheckConstraint(condition=models.Q(quantity_reserved__gte=0), name="stock_reserved_nonnegative"),
        ]

    def __str__(self) -> str:
        return f"{self.variant.sku}: avail={self.quantity_available} res={self.quantity_reserved}"

    @property
    def is_low_stock(self) -> bool:
        return self.quantity_available <= self.low_stock_threshold


class StockMovement(TimeStampedModel):
    """حركة مخزون إلحاقية برصيد بعد الحركة — مرجع كل تعديل."""

    TYPE_IN = "in"
    TYPE_OUT = "out"
    TYPE_RESERVE = "reserve"
    TYPE_RELEASE = "release"
    TYPE_ADJUST = "adjust"
    TYPE_CHOICES = [
        (TYPE_IN, "إدخال"),
        (TYPE_OUT, "إخراج"),
        (TYPE_RESERVE, "حجز"),
        (TYPE_RELEASE, "تحرير"),
        (TYPE_ADJUST, "تسوية"),
    ]

    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="stock_movements")
    movement_type = models.CharField(max_length=16, choices=TYPE_CHOICES, db_index=True)
    quantity_delta = models.IntegerField()  # موجب للإدخال/الحجز، سالب للإخراج/التحرير حسب النوع
    balance_available_after = models.PositiveIntegerField()
    balance_reserved_after = models.PositiveIntegerField()
    reference_type = models.CharField(max_length=32, blank=True)  # order/purchase/manual...
    reference_id = models.CharField(max_length=64, blank=True, db_index=True)
    reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="stock_movements"
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["variant", "created_at"])]

    def __str__(self) -> str:
        return f"{self.movement_type} {self.quantity_delta:+d} @{self.variant.sku}"


class StockReservation(TimeStampedModel):
    """حجز مؤقت مرتبط بطلب/سلة — ينتهي تلقائيًا ما لم يُؤكَّد."""

    STATUS_ACTIVE = "active"
    STATUS_CONFIRMED = "confirmed"
    STATUS_RELEASED = "released"
    STATUS_EXPIRED = "expired"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "نشط"),
        (STATUS_CONFIRMED, "مؤكد"),
        (STATUS_RELEASED, "محرر"),
        (STATUS_EXPIRED, "منتهٍ"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="reservations")
    quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True)
    reference_type = models.CharField(max_length=32, blank=True)
    reference_id = models.CharField(max_length=64, blank=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name="reservation_qty_positive")]

    def __str__(self) -> str:
        return f"res {self.variant.sku} x{self.quantity} ({self.status})"
