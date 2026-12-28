"""اختبارات الحسابات والصلاحيات: مصادقة، قفل، تجديد، عناوين، أدوار، IDOR."""

from __future__ import annotations

import os

import pytest
from django.test import Client

from apps.accounts.models import Role, User, UserRole
from apps.accounts.services import ensure_roles
from apps.core.permissions import ROLE_ADMIN, ROLE_CUSTOMER, user_has_role

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1/accounts"


@pytest.fixture
def client_db(db):
    return Client()


def _register(client, email="new@example.com"):
    return client.post(
        f"{API}/register/",
        data={"email": email, "password": PW, "full_name": "مستخدم جديد"},
        content_type="application/json",
    )


@pytest.mark.django_db
def test_register_creates_customer_with_hashed_password(client_db):
    resp = _register(client_db)
    assert resp.status_code == 201, resp.content
    body = resp.json()
    assert body["user"]["email"] == "new@example.com"
    assert ROLE_CUSTOMER in body["user"]["roles"]
    user = User.objects.get(email="new@example.com")
    assert user.password != PW and user.check_password(PW)
    assert body["access_token"] and body["refresh_token"]


@pytest.mark.django_db
def test_register_duplicate_email_rejected(client_db):
    assert _register(client_db).status_code == 201
    resp = _register(client_db)
    assert resp.status_code == 409


@pytest.mark.django_db
def test_register_weak_password_rejected(client_db):
    resp = client_db.post(
        f"{API}/register/", data={"email": "w@example.com", "password": "123"}, content_type="application/json"
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_login_wrong_password_then_lockout(client_db):
    _register(client_db)
    for _ in range(5):
        resp = client_db.post(
            f"{API}/login/",
            data={"email": "new@example.com", "password": "WrongPass999!"},
            content_type="application/json",
        )
        assert resp.status_code == 401
    # المحاولة السادسة: حساب مقفل حتى بكلمة المرور الصحيحة
    resp = client_db.post(
        f"{API}/login/", data={"email": "new@example.com", "password": PW}, content_type="application/json"
    )
    assert resp.status_code == 423


@pytest.mark.django_db
def test_login_success_and_me(client_db):
    _register(client_db)
    resp = client_db.post(
        f"{API}/login/", data={"email": "new@example.com", "password": PW}, content_type="application/json"
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    me = client_db.get(f"{API}/me/", HTTP_AUTHORIZATION=f"Token {token}")
    assert me.status_code == 200 and me.json()["email"] == "new@example.com"
    anon = client_db.get(f"{API}/me/")
    assert anon.status_code in (401, 403)


@pytest.mark.django_db
def test_refresh_rotation_invalidates_old(client_db):
    body = _register(client_db).json()
    old = body["refresh_token"]
    resp = client_db.post(f"{API}/refresh/", data={"refresh_token": old}, content_type="application/json")
    assert resp.status_code == 200
    new = resp.json()["refresh_token"]
    assert new != old
    # إعادة استخدام القديم مرفوضة
    replay = client_db.post(f"{API}/refresh/", data={"refresh_token": old}, content_type="application/json")
    assert replay.status_code == 401


@pytest.mark.django_db
def test_logout_revokes_sessions(client_db):
    body = _register(client_db).json()
    token, refresh = body["access_token"], body["refresh_token"]
    out = client_db.post(f"{API}/logout/", HTTP_AUTHORIZATION=f"Token {token}")
    assert out.status_code == 204
    assert client_db.get(f"{API}/me/", HTTP_AUTHORIZATION=f"Token {token}").status_code in (401, 403)
    assert (
        client_db.post(f"{API}/refresh/", data={"refresh_token": refresh}, content_type="application/json").status_code
        == 401
    )


@pytest.mark.django_db
def test_change_password_revokes_other_sessions(client_db):
    body = _register(client_db).json()
    token = body["access_token"]
    resp = client_db.post(
        f"{API}/change-password/",
        data={"current_password": PW, "new_password": "NewStrongPass456!"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
    )
    assert resp.status_code == 200, resp.content
    # التوكن القديم مبطل، والجديد يعمل
    assert client_db.get(f"{API}/me/", HTTP_AUTHORIZATION=f"Token {token}").status_code in (401, 403)
    assert client_db.get(f"{API}/me/", HTTP_AUTHORIZATION=f"Token {resp.json()['access_token']}").status_code == 200


@pytest.mark.django_db
def test_address_ownership_and_default_uniqueness(client_db):
    a = _register(client_db, "a@example.com").json()
    b = _register(client_db, "b@example.com").json()
    addr = {"recipient_name": "أ", "phone": "0100", "city": "القاهرة", "street": "شارع 1", "is_default": True}
    ra = client_db.post(
        f"{API}/addresses/", data=addr, content_type="application/json", HTTP_AUTHORIZATION=f"Token {a['access_token']}"
    )
    assert ra.status_code == 201
    addr_id = ra.json()["id"]
    # مستخدم آخر لا يرى عنوان غيره (IDOR)
    assert (
        client_db.get(f"{API}/addresses/{addr_id}/", HTTP_AUTHORIZATION=f"Token {b['access_token']}").status_code == 404
    )
    # عنوان افتراضي ثانٍ يلغي الأول
    addr2 = {**addr, "street": "شارع 2"}
    client_db.post(
        f"{API}/addresses/",
        data=addr2,
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {a['access_token']}",
    )
    defaults = User.objects.get(email="a@example.com").addresses.filter(is_default=True)
    assert defaults.count() == 1


@pytest.mark.django_db
def test_admin_assign_role_revokes_sessions_and_customer_forbidden(client_db):
    roles = ensure_roles()
    admin = User.objects.create_user(email="admin@example.com", password=PW)
    UserRole.objects.create(user=admin, role=roles[ROLE_ADMIN], is_active=True)
    customer_body = _register(client_db, "target@example.com").json()
    target = User.objects.get(email="target@example.com")
    # العميل لا يستطيع إسناد أدوار
    forbidden = client_db.post(
        f"{API}/admin/users/{target.id}/roles/",
        data={"role_code": "support_agent"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {customer_body['access_token']}",
    )
    assert forbidden.status_code == 403
    # المدير يسند الدور
    admin_login = client_db.post(
        f"{API}/login/", data={"email": "admin@example.com", "password": PW}, content_type="application/json"
    )
    admin_token = admin_login.json()["access_token"]
    ok = client_db.post(
        f"{API}/admin/users/{target.id}/roles/",
        data={"role_code": "support_agent"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {admin_token}",
    )
    assert ok.status_code == 200, ok.content
    assert user_has_role(target, "support_agent") is True
    # جلسات الهدف القديمة مبطلة
    assert client_db.get(f"{API}/me/", HTTP_AUTHORIZATION=f"Token {customer_body['access_token']}").status_code in (
        401,
        403,
    )
    # إلغاء الدور
    gone = client_db.delete(
        f"{API}/admin/users/{target.id}/roles/?role_code=support_agent", HTTP_AUTHORIZATION=f"Token {admin_token}"
    )
    assert gone.status_code == 200
    assert user_has_role(target, "support_agent") is False


@pytest.mark.django_db
def test_roles_list_admin_only(client_db):
    ensure_roles()
    body = _register(client_db).json()
    assert client_db.get(f"{API}/roles/", HTTP_AUTHORIZATION=f"Token {body['access_token']}").status_code == 403
    codes = {r.code for r in Role.objects.all()}
    assert len(codes) == 8
