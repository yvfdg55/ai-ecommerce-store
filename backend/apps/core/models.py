"""نماذج النواة: Outbox، مفاتيح عدم التكرار، سجل التدقيق."""

from __future__ import annotations

import uuid

from django.db import models


class TimeStampedModel(models.Model):
    """أساس زمني موحد لكل الجداول التشغيلية."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SoftDeleteModel(TimeStampedModel):
    """حذف ناعم للكيانات التجارية القابلة للأرشفة فقط."""

    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def soft_delete(self) -> None:
        from django.utils import timezone

        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])


class OutboxEvent(TimeStampedModel):
    """حدث موثوق يُكتب داخل معاملة العمل ثم يُنشر لاحقًا (ADR-004)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    aggregate_type = models.CharField(max_length=64)
    aggregate_id = models.CharField(max_length=64, db_index=True)
    event_type = models.CharField(max_length=128, db_index=True)
    payload = models.JSONField(default=dict)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    attempts = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.event_type}:{self.aggregate_id}"


class IdempotencyKey(TimeStampedModel):
    """منع تكرار الطلبات والمدفوعات على مستوى قاعدة البيانات (SEC-DB-04)."""

    key = models.CharField(max_length=128, unique=True, db_index=True)
    scope = models.CharField(max_length=64)  # orders.create / payments.charge ...
    result_type = models.CharField(max_length=64, blank=True)
    result_id = models.CharField(max_length=64, blank=True)
    request_hash = models.CharField(max_length=64, blank=True)

    def __str__(self) -> str:
        return f"{self.scope}:{self.key}"


class AuditLog(TimeStampedModel):
    """سجل تدقيق إلحاقي — لا يُعدَّل من التطبيق (SEC-AI-07)."""

    actor_type = models.CharField(max_length=32, db_index=True)  # user/system/payment/ai
    actor_id = models.CharField(max_length=64, blank=True, db_index=True)
    action = models.CharField(max_length=128, db_index=True)
    entity_type = models.CharField(max_length=64, blank=True)
    entity_id = models.CharField(max_length=64, blank=True, db_index=True)
    metadata = models.JSONField(default=dict)  # منقّاة: بلا أسرار أو بيانات دفع
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["entity_type", "entity_id"])]

    def __str__(self) -> str:
        return f"{self.action} by {self.actor_type}:{self.actor_id}"
