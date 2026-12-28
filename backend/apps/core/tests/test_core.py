"""اختبارات النواة: Outbox، عدم التكرار، التدقيق، نقطة الصحة."""
from __future__ import annotations

import os

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Role, User, UserRole
from apps.core.exceptions import InsufficientStock
from apps.core.models import AuditLog, IdempotencyKey, OutboxEvent
from apps.core.permissions import ROLE_CUSTOMER, user_has_role
from apps.core.services import (
    IdempotencyConflict,
    audit,
    complete_idempotent,
    emit_outbox,
    get_or_create_idempotent,
)
from apps.core.tasks import dispatch_event

TEST_PASSWORD = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")


@pytest.mark.django_db
def test_health_endpoint_ready(client: Client):
    resp = client.get("/api/v1/health/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"


@pytest.mark.django_db
def test_outbox_emit_and_dispatch_without_handler():
    event = emit_outbox(
        aggregate_type="order", aggregate_id="42", event_type="order.created", payload={"id": 42}
    )
    assert OutboxEvent.objects.count() == 1
    # بلا مستهلك مسجل: لا يُفقد الحدث ولا يُعلَّم منشورًا
    assert dispatch_event(event) is False
    event.refresh_from_db()
    assert event.published_at is None


@pytest.mark.django_db
def test_outbox_dispatch_with_handler():
    handled = []
    from apps.core import tasks

    tasks.EVENT_HANDLERS["test.event"] = lambda e: handled.append(e.id)
    try:
        event = emit_outbox(aggregate_type="x", aggregate_id="1", event_type="test.event", payload={})
        assert dispatch_event(event) is True
        assert handled == [event.id]
    finally:
        tasks.EVENT_HANDLERS.pop("test.event", None)


@pytest.mark.django_db
def test_idempotency_first_then_replay_same_payload():
    record, created = get_or_create_idempotent(scope="orders.create", key="k1", payload={"a": 1})
    assert created is True
    complete_idempotent(record, result_type="order", result_id="7")
    record2, created2 = get_or_create_idempotent(scope="orders.create", key="k1", payload={"a": 1})
    assert created2 is False
    assert record2.pk == record.pk
    assert record2.result_id == "7"
    assert IdempotencyKey.objects.count() == 1


@pytest.mark.django_db
def test_idempotency_conflict_on_different_payload():
    get_or_create_idempotent(scope="orders.create", key="k2", payload={"a": 1})
    with pytest.raises(IdempotencyConflict):
        get_or_create_idempotent(scope="orders.create", key="k2", payload={"a": 2})


@pytest.mark.django_db
def test_audit_log_created():
    log = audit(actor_type="user", actor_id="5", action="order.created", entity_type="order", entity_id="9")
    assert AuditLog.objects.count() == 1
    assert log.created_at <= timezone.now()


def test_business_error_status():
    err = InsufficientStock()
    assert err.status == 409
    assert err.code == "insufficient_stock"


@pytest.mark.django_db
def test_user_has_role_active_assignment_only():
    user = User.objects.create_user(email="c@example.com", password=TEST_PASSWORD)
    role = Role.objects.create(code=ROLE_CUSTOMER, name_ar="عميل")
    assert user_has_role(user, ROLE_CUSTOMER) is False
    UserRole.objects.create(user=user, role=role, is_active=True)
    assert user_has_role(user, ROLE_CUSTOMER) is True
    # إلغاء الإسناد يمنع الدور فورًا
    UserRole.objects.filter(user=user).update(is_active=False)
    assert user_has_role(user, ROLE_CUSTOMER) is False


@pytest.mark.django_db
def test_inactive_role_blocks_assignment_clean():
    from django.core.exceptions import ValidationError

    user = User.objects.create_user(email="d@example.com", password=TEST_PASSWORD)
    role = Role.objects.create(code="support_agent", name_ar="دعم", is_active=False)
    with pytest.raises(ValidationError):
        UserRole(user=user, role=role, is_active=True).clean()


@pytest.mark.django_db
def test_password_hashed_not_plaintext():
    user = User.objects.create_user(email="e@example.com", password=TEST_PASSWORD)
    assert user.password != TEST_PASSWORD
    assert user.check_password(TEST_PASSWORD)
