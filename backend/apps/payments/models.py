"""نماذج المدفوعات: محاولة دفع، سجل معاملات، استرداد، أحداث Webhook.

لا بيانات بطاقة هنا أبدًا — مرجع المزود فقط (SEC-PAY-01).
"""

from __future__ import annotations

import uuid

from django.db import models

from apps.core.models import TimeStampedModel


class Payment(TimeStampedModel):
    STATUS_CREATED = "created"
    STATUS_PENDING = "pending"
    STATUS_SUCCEEDED = "succeeded"
    STATUS_FAILED = "failed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_CREATED, "أُنشئت"),
        (STATUS_PENDING, "قيد المعالجة"),
        (STATUS_SUCCEEDED, "ناجحة"),
        (STATUS_FAILED, "فاشلة"),
        (STATUS_CANCELLED, "ملغاة"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=32, default="mock")
    provider_payment_id = models.CharField(max_length=128, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="EGP")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_CREATED, db_index=True)
    idempotency_key = models.CharField(max_length=128, unique=True, db_index=True)
    checkout_url = models.URLField(max_length=500, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="payments_initiated"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_payment_id"],
                condition=models.Q(provider_payment_id__gt=""),
                name="unique_provider_payment",
            )
        ]

    def __str__(self) -> str:
        return f"{self.provider}:{self.provider_payment_id or self.id} ({self.status})"


class PaymentTransaction(TimeStampedModel):
    """سجل محاولة/نتيجة من المزود — مرجع المطابقة المالية (SEC-PAY-05)."""

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="transactions")
    provider_event_id = models.CharField(max_length=128, blank=True, db_index=True)
    event_type = models.CharField(max_length=64)  # charge.succeeded / charge.failed ...
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status_snapshot = models.CharField(max_length=32, blank=True)
    raw_status = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.event_type} @{self.payment_id}"


class Refund(TimeStampedModel):
    STATUS_REQUESTED = "requested"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_PROCESSED = "processed"
    STATUS_CHOICES = [
        (STATUS_REQUESTED, "مطلوب"),
        (STATUS_APPROVED, "معتمد"),
        (STATUS_REJECTED, "مرفوض"),
        (STATUS_PROCESSED, "منفذ"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_REQUESTED, db_index=True)
    requested_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="refunds_requested"
    )
    decided_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="refunds_decided"
    )
    provider_refund_id = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"refund {self.amount} ({self.status})"


class WebhookEvent(TimeStampedModel):
    """كل حدث Webhook وارد يُسجَّل قبل معالجته — منع التكرار عبر event_id الفريد."""

    provider = models.CharField(max_length=32, db_index=True)
    provider_event_id = models.CharField(max_length=128, db_index=True)
    event_type = models.CharField(max_length=64, db_index=True)
    payload_hash = models.CharField(max_length=64)
    signature_valid = models.BooleanField(default=False)
    processed = models.BooleanField(default=False)
    processing_notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["provider", "provider_event_id"], name="unique_webhook_event")]

    def __str__(self) -> str:
        return f"{self.provider}:{self.provider_event_id} ({self.event_type})"
