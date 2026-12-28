"""اختبارات عمليات الإدارة: صحة تفصيلية، سجل تدقيق للقراءة فقط، وصندوق صادر."""

from __future__ import annotations

import os

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.accounts.services import assign_role, ensure_roles, issue_access_token
from apps.core.models import AuditLog, OutboxEvent

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def world(db):
    ensure_roles()
    admin = User.objects.create_user(email="admin-ops@example.com", password=PW)
    assign_role(actor=admin, target_user=admin, role_code="administrator")
    cust = User.objects.create_user(email="ops-cust@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    AuditLog.objects.create(
        actor_type="user",
        actor_id=str(admin.id),
        action="test.action",
        entity_type="order",
        entity_id="x1",
        metadata={"ok": True},
    )
    OutboxEvent.objects.create(aggregate_type="order", aggregate_id="x1", event_type="order.created", payload={"a": 1})
    return {"admin": admin, "cust": cust}


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_detailed_health_public_and_reports_db(world):
    client = Client()
    resp = client.get(f"{API}/adminops/health/detailed/")
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body["status"] == "ready" and body["checks"]["database"] is True
    assert body["checks"]["outbox_pending"] >= 1


@pytest.mark.django_db
def test_audit_log_admin_finance_only_readonly(world):
    client = Client()
    denied = client.get(f"{API}/adminops/audit-logs/", **_auth(world["cust"]))
    assert denied.status_code == 403, denied.content
    ok = client.get(f"{API}/adminops/audit-logs/?action=test.action", **_auth(world["admin"]))
    assert ok.status_code == 200, ok.content
    assert len(ok.json()) == 1 and ok.json()[0]["action"] == "test.action"
    # لا مسار تعديل/حذف لسجل التدقيق
    put = client.put(f"{API}/adminops/audit-logs/", data="{}", content_type="application/json", **_auth(world["admin"]))
    assert put.status_code == 405, put.content


@pytest.mark.django_db
def test_outbox_pending_admin_only(world):
    client = Client()
    denied = client.get(f"{API}/adminops/outbox/pending/", **_auth(world["cust"]))
    assert denied.status_code == 403, denied.content
    ok = client.get(f"{API}/adminops/outbox/pending/", **_auth(world["admin"]))
    assert ok.status_code == 200, ok.content
    assert len(ok.json()) >= 1 and ok.json()[0]["event_type"] == "order.created"
