"""نماذج الإشعارات: قوالب وإرسالات موثقة الحالة وقنوات."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class NotificationTemplate(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True, db_index=True)
    channel = models.CharField(max_length=16, default="email")  # email/in_app/sms
    subject = models.CharField(max_length=200, blank=True)
    body_template = models.TextField(blank=True)  # قالب نصي بلا تنفيذ كود
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.channel})"


class Notification(TimeStampedModel):
    STATUS_QUEUED = "queued"
    STATUS_SENT = "sent"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [(STATUS_QUEUED, "في الانتظار"), (STATUS_SENT, "تم الإرسال"), (STATUS_FAILED, "فشل")]

    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notifications", null=True, blank=True
    )
    recipient_email = models.EmailField(blank=True)
    channel = models.CharField(max_length=16, default="email")
    template_code = models.CharField(max_length=64, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_QUEUED, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    reference_type = models.CharField(max_length=32, blank=True)
    reference_id = models.CharField(max_length=64, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at", "created_at"])]

    def __str__(self) -> str:
        return f"{self.channel}:{self.template_code} ({self.status})"
