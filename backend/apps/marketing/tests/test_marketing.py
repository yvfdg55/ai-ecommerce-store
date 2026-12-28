"""اختبارات التسويق: كوبونات خادمية بحدودها، ومنع تعديل used_count من العميل."""

from __future__ import annotations

import json
import os
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import assign_role, ensure_roles, issue_access_token

from ..models import Coupon
from ..services import compute_discount, validate_coupon

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def world(db):
    ensure_roles()
    cust = User.objects.create_user(email="mkt-cust@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    mkt = User.objects.create_user(email="mkt-mgr@example.com", password=PW)
    assign_role(actor=mkt, target_user=mkt, role_code="marketing_manager")
    now = timezone.now()
    coupon = Coupon.objects.create(
        code="WELCOME10",
        discount_type="percent",
        discount_value=Decimal("10"),
        min_order_amount=Decimal("200"),
        max_discount_amount=Decimal("50"),
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=30),
    )
    expired = Coupon.objects.create(
        code="OLD", discount_type="fixed", discount_value=Decimal("5"), ends_at=now - timedelta(days=1)
    )
    return {"cust": cust, "mkt": mkt, "coupon": coupon, "expired": expired}


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_validate_coupon_percent_capped_and_min_order(world):
    client = Client()
    ok = client.post(
        f"{API}/marketing/coupons/validate/",
        data=json.dumps({"code": "welcome10", "subtotal": "1000"}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert ok.status_code == 200, ok.content
    assert ok.json()["discount"] == "50.00"  # 10% من 1000 = 100، بسقف 50

    below = client.post(
        f"{API}/marketing/coupons/validate/",
        data=json.dumps({"code": "WELCOME10", "subtotal": "100"}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert below.status_code == 400, below.content

    expired = client.post(
        f"{API}/marketing/coupons/validate/",
        data=json.dumps({"code": "OLD", "subtotal": "500"}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert expired.status_code == 400, expired.content


@pytest.mark.django_db
def test_compute_discount_fixed_and_subtotal_cap(world):
    c = Coupon(discount_type="fixed", discount_value=Decimal("9999"))
    assert compute_discount(c, Decimal("120")) == Decimal("120")


@pytest.mark.django_db
def test_coupon_admin_marketing_only_and_used_count_readonly(world):
    client = Client()
    denied = client.get(f"{API}/marketing/coupons/", **_auth(world["cust"]))
    assert denied.status_code == 403, denied.content

    created = client.post(
        f"{API}/marketing/coupons/",
        data=json.dumps({"code": "NEW5", "discount_type": "fixed", "discount_value": "5", "used_count": 999}),
        content_type="application/json",
        **_auth(world["mkt"]),
    )
    assert created.status_code == 201, created.content
    assert created.json()["used_count"] == 0  # لا يمكن للعميل/المسوق تصفير أو رفع العداد مباشرة

    # الكوبون المنتهي مرفوض على مستوى الخدمة أيضًا
    from apps.core.exceptions import BusinessError

    with pytest.raises(BusinessError):
        validate_coupon(code="OLD", user=world["cust"], subtotal=Decimal("500"))
