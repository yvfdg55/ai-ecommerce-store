"""خدمات النواة: Outbox وعدم التكرار والتدقيق.

تُستخدم داخل معاملات العمل الذرية. لا منطق تجاري هنا.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from django.db import transaction

from .models import AuditLog, IdempotencyKey, OutboxEvent


def request_fingerprint(payload: dict[str, Any]) -> str:
    """بصمة حتمية للحمولة لكشف إعادة استخدام مفتاح بمحتوى مختلف."""
    raw = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def emit_outbox(*, aggregate_type: str, aggregate_id: str, event_type: str, payload: dict[str, Any]) -> OutboxEvent:
    """إنشاء حدث Outbox — يجب استدعاؤها داخل معاملة العمل نفسها."""
    return OutboxEvent.objects.create(
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        event_type=event_type,
        payload=payload,
    )


def audit(
    *,
    actor_type: str,
    action: str,
    actor_id: str = "",
    entity_type: str = "",
    entity_id: str = "",
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """تسجيل تدقيقي منقّى. الأسرار لا تُمرَّر هنا أبدًا من المستدعين."""
    return AuditLog.objects.create(
        actor_type=actor_type,
        actor_id=str(actor_id),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        metadata=metadata or {},
        ip_address=ip_address or None,
    )


class IdempotencyConflict(Exception):
    """أُعيد استخدام المفتاح بمحتوى مختلف — يجب رفضه لا تنفيذه."""


def get_or_create_idempotent(
    *, scope: str, key: str, payload: dict[str, Any]
) -> tuple[IdempotencyKey, bool]:
    """احجز مفتاح عدم التكرار. يعيد (سجل، هل هو أول تنفيذ).

    عند التكرار بنفس المحتوى يعيد السجل القائم ليقرأ المستدعي النتيجة الأولى.
    عند التكرار بمحتوى مختلف يرفع IdempotencyConflict.
    """
    fingerprint = request_fingerprint(payload)
    with transaction.atomic():
        record, created = IdempotencyKey.objects.get_or_create(
            key=key,
            defaults={"scope": scope, "request_hash": fingerprint},
        )
        if not created and record.request_hash and record.request_hash != fingerprint:
            raise IdempotencyConflict("Idempotency key reused with different payload")
        if record.scope != scope and not created:
            raise IdempotencyConflict("Idempotency key reused in different scope")
        return record, created


def complete_idempotent(record: IdempotencyKey, *, result_type: str, result_id: str) -> None:
    record.result_type = result_type
    record.result_id = str(result_id)
    record.save(update_fields=["result_type", "result_id", "updated_at"])
