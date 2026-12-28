"""نماذج الشحن: طرق بأسعار مناطق، وشحنات مرتبطة بالطلبات."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class ShippingMethod(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    free_over_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    estimated_days_min = models.PositiveIntegerField(default=1)
    estimated_days_max = models.PositiveIntegerField(default=3)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "code"]
        constraints = [models.CheckConstraint(condition=models.Q(base_price__gte=0), name="ship_base_nonnegative")]

    def __str__(self) -> str:
        return self.name


class ShippingZone(TimeStampedModel):
    method = models.ForeignKey(ShippingMethod, on_delete=models.CASCADE, related_name="zones")
    country = models.CharField(max_length=2)
    region = models.CharField(max_length=64, blank=True)  # فارغ = كل المناطق
    price_override = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["country", "region"]
        constraints = [models.UniqueConstraint(fields=["method", "country", "region"], name="unique_zone_per_method")]

    def __str__(self) -> str:
        return f"{self.method.code}:{self.country}/{self.region}"


class Shipment(TimeStampedModel):
    STATUS_PREPARING = "preparing"
    STATUS_DISPATCHED = "dispatched"
    STATUS_IN_TRANSIT = "in_transit"
    STATUS_OUT_FOR_DELIVERY = "out_for_delivery"
    STATUS_DELIVERED = "delivered"
    STATUS_FAILED = "failed"
    STATUS_RETURNED = "returned"
    STATUS_CHOICES = [
        (STATUS_PREPARING, "قيد التجهيز"),
        (STATUS_DISPATCHED, "تم التسليم للناقل"),
        (STATUS_IN_TRANSIT, "في الطريق"),
        (STATUS_OUT_FOR_DELIVERY, "خرج للتوصيل"),
        (STATUS_DELIVERED, "تم التوصيل"),
        (STATUS_FAILED, "تعذر التوصيل"),
        (STATUS_RETURNED, "مُعاد"),
    ]

    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="shipment")
    method = models.ForeignKey(ShippingMethod, on_delete=models.PROTECT, related_name="shipments")
    tracking_number = models.CharField(max_length=64, blank=True, db_index=True)
    carrier = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=STATUS_PREPARING, db_index=True)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"shipment:{self.tracking_number or self.order_id} ({self.status})"
