"""اختبارات الإشعارات: قوالب آمنة، صندوق مالك فقط، قراءة، وصلاحيات القوالب."""

from __future__ import annotations

import os

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.accounts.services import assign_role, ensure_roles, issue_access_token

from ..models import NotificationTemplate
from ..services import notify

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def world(db):
    ensure_roles()
    cust = User.objects.create_user(email="notif-cust@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    other = User.objects.create_user(email="notif-other@example.com", password=PW)
    assign_role(actor=other, target_user=other, role_code="customer")
    admin = User.objects.create_user(email="admin-notif@example.com", password=PW)
    assign_role(actor=admin, target_user=admin, role_code="administrator")
    NotificationTemplate.objects.create(
        code="order_paid", channel="in_app", subject="تم الدفع $order_id", body_template="طلبك $order_id جاهز ${evil}"
    )
    return {"cust": cust, "other": other, "admin": admin}


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_notify_renders_safe_context_only(world):
    n = notify(user=world["cust"], template_code="order_paid", channel="in_app", context={"order_id": "O-9"})
    assert n.subject == "تم الدفع O-9"
    assert "O-9" in n.body
    assert "${evil}" in n.body  # تعويض آمن فقط — لا تنفيذ تعبيرات


@pytest.mark.django_db
def test_inbox_owner_only_and_mark_read_idor(world):
    n = notify(user=world["cust"], template_code="order_paid", channel="in_app", context={"order_id": "O-1"})
    client = Client()
    mine = client.get(f"{API}/notifications/mine/", **_auth(world["cust"]))
    assert mine.status_code == 200 and len(mine.json()) == 1
    others = client.get(f"{API}/notifications/mine/", **_auth(world["other"]))
    assert others.json() == []

    idor = client.post(f"{API}/notifications/{n.id}/read/", **_auth(world["other"]))
    assert idor.status_code == 404, idor.content
    n.refresh_from_db()
    assert n.read_at is None

    ok = client.post(f"{API}/notifications/{n.id}/read/", **_auth(world["cust"]))
    assert ok.status_code == 200, ok.content
    assert ok.json()["read_at"] is not None


@pytest.mark.django_db
def test_templates_admin_only(world):
    client = Client()
    denied = client.get(f"{API}/notifications/templates/", **_auth(world["cust"]))
    assert denied.status_code == 403, denied.content
    ok = client.get(f"{API}/notifications/templates/", **_auth(world["admin"]))
    assert ok.status_code == 200, ok.content
    assert ok.json()[0]["code"] == "order_paid"
