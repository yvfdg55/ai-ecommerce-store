"""مهام خلفية للنواة: نشر أحداث Outbox بأمان وإعادة محدودة."""

from __future__ import annotations

import logging

from celery import shared_task
from django.utils import timezone

from .models import OutboxEvent

logger = logging.getLogger(__name__)

MAX_OUTBOX_ATTEMPTS = 5


@shared_task(bind=True, max_retries=3)
def publish_outbox_batch(self, limit: int = 100) -> int:
    """يقرأ أحداثًا غير منشورة ويعلّمها منشورة بعد معالجتها المسجلة.

    المعالجة الفعلية لكل نوع حدث تتم في خدمات الوحدات المستقبلة عبر
    مستهلكين مسجلين هنا لاحقًا؛ هذه المهمة تضمن عدم الفقدان الصامت:
    الحدث لا يُعلَّم منشورًا إلا بعد نجاح المستهلك أو غيابه الموثق.
    """
    published = 0
    events = list(
        OutboxEvent.objects.filter(published_at__isnull=True, attempts__lt=MAX_OUTBOX_ATTEMPTS).order_by("created_at")[
            :limit
        ]
    )
    for event in events:
        try:
            handled = dispatch_event(event)
        except Exception:  # تسجيل ثم إعادة لاحقة — لا فقدان صامت
            event.attempts += 1
            event.save(update_fields=["attempts", "updated_at"])
            logger.exception("Outbox dispatch failed for %s", event.event_type)
            continue
        if handled:
            event.published_at = timezone.now()
            event.save(update_fields=["published_at", "updated_at"])
            published += 1
    return published


def dispatch_event(event: OutboxEvent) -> bool:
    """نقطة توزيع الأحداث. الوحدات تسجل مستهلكيها في EVENT_HANDLERS."""
    handler = EVENT_HANDLERS.get(event.event_type)
    if handler is None:
        # حدث بلا مستهلك حاليًا: يُبقى غير منشور للمراجعة لا يُفقد
        logger.info("No handler registered for outbox event %s", event.event_type)
        return False
    handler(event)
    return True


EVENT_HANDLERS: dict[str, object] = {}
