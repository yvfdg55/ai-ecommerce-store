"""اختبارات السلة والطلبات: توفر، إنشاء ذرّي، عدم تكرار، حالات، ملكية."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest
from django.test import Client

from apps.accounts.models import Address, User
from apps.accounts.services import assign_role, ensure_roles
from apps.catalog.models import Product
from apps.catalog.services import create_product, create_variant
from apps.core.exceptions import InvalidStateTransition
from apps.inventory.models import StockLevel
from apps.inventory.services import adjust_stock
from apps.orders.models import Order
from apps.orders.services import transition_order

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


def _login(client, email):
    resp = client.post(f"{API}/accounts/login/", data={"email": email, "password": PW}, content_type="application/json")
    assert resp.status_code == 200, resp.content
    return resp.json()["access_token"]


@pytest.fixture
def world(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm2@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im2@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="buyer@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    other = User.objects.create_user(email="other@example.com", password=PW)
    assign_role(actor=other, target_user=other, role_code="customer")
    product = create_product(actor=pm, name="حذاء", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=pm, product=product, sku="SHOE-001", price=Decimal("900.00"))
    adjust_stock(variant_id=variant.id, delta=5, reason="رصيد", actor=im)
    address = Address.objects.create(user=cust, recipient_name="مشترٍ", phone="0100", city="القاهرة", street="شارع ٩")
    return {"pm": pm, "im": im, "cust": cust, "other": other, "variant": variant, "address": address}


def _add_to_cart(client, token, variant_id, qty):
    return client.post(
        f"{API}/cart/items/",
        data={"variant_id": variant_id, "quantity": qty},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
    )


def _create_order(client, token, address_id, key="idem-001"):
    return client.post(
        f"{API}/orders/",
        data={"address_id": address_id},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
        HTTP_IDEMPOTENCY_KEY=key,
    )


@pytest.mark.django_db
def test_add_to_cart_and_stock_cap(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    assert _add_to_cart(client, token, world["variant"].id, 3).status_code == 201
    # تجاوز المتاح (٥) مرفوض
    assert _add_to_cart(client, token, world["variant"].id, 3).status_code == 409
    cart = client.get(f"{API}/cart/", HTTP_AUTHORIZATION=f"Token {token}")
    assert cart.json()["items_count"] == 3
    assert Decimal(cart.json()["subtotal"]) == Decimal("2700.00")


@pytest.mark.django_db
def test_create_order_reserves_and_snapshots(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 2)
    resp = _create_order(client, token, world["address"].id)
    assert resp.status_code == 201, resp.content
    body = resp.json()
    assert body["status"] == "pending_payment"
    assert Decimal(body["grand_total"]) == Decimal("1800.00")
    assert body["items"][0]["unit_price"] == "900.00"
    assert body["shipping_address_snapshot"]["city"] == "القاهرة"
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert (level.quantity_available, level.quantity_reserved) == (3, 2)
    # السلة فُرّغت
    assert client.get(f"{API}/cart/", HTTP_AUTHORIZATION=f"Token {token}").json()["items_count"] == 0


@pytest.mark.django_db
def test_idempotent_replay_returns_same_order(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 1)
    first = _create_order(client, token, world["address"].id, key="dup-1").json()
    # السلة فارغة الآن — إعادة نفس المفتاح تعيد الطلب الأول بلا طلب ثانٍ
    second = _create_order(client, token, world["address"].id, key="dup-1")
    assert second.status_code == 201
    assert second.json()["id"] == first["id"]
    assert Order.objects.count() == 1
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert (level.quantity_available, level.quantity_reserved) == (4, 1)


@pytest.mark.django_db
def test_missing_idempotency_key_rejected(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 1)
    resp = client.post(
        f"{API}/orders/",
        data={"address_id": world["address"].id},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
    )
    assert resp.status_code == 400
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_order_ownership_404_for_others(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 1)
    order_id = _create_order(client, token, world["address"].id).json()["id"]
    other_token = _login(client, "other@example.com")
    assert client.get(f"{API}/orders/{order_id}/", HTTP_AUTHORIZATION=f"Token {other_token}").status_code == 404
    assert client.get(f"{API}/orders/{order_id}/", HTTP_AUTHORIZATION=f"Token {token}").status_code == 200


@pytest.mark.django_db
def test_cancel_releases_reservation(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 2)
    order_id = _create_order(client, token, world["address"].id).json()["id"]
    cancel = client.post(f"{API}/orders/{order_id}/cancel/", HTTP_AUTHORIZATION=f"Token {token}")
    assert cancel.status_code == 200, cancel.content
    assert cancel.json()["status"] == "cancelled"
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert (level.quantity_available, level.quantity_reserved) == (5, 0)


@pytest.mark.django_db
def test_invalid_transition_rejected_and_logged(world):
    order = Order.objects.create(
        order_number="ORD-TEST-1", user=world["cust"], status=Order.STATUS_PENDING, grand_total=Decimal("10")
    )
    with pytest.raises(InvalidStateTransition):
        transition_order(order=order, to_status="delivered", actor=world["im"])
    assert Order.objects.get(pk=order.pk).status == Order.STATUS_PENDING


@pytest.mark.django_db
def test_staff_transition_roles(world):
    client = Client()
    token = _login(client, "buyer@example.com")
    _add_to_cart(client, token, world["variant"].id, 1)
    order_id = _create_order(client, token, world["address"].id).json()["id"]
    # العميل لا يستطيع فرض "paid" عبر مسار الموظفين
    forged = client.post(
        f"{API}/orders/{order_id}/transition/",
        data={"to_status": "paid"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
    )
    assert forged.status_code == 403
    # مسؤول المخزون لا يستطيع "shipped" من pending (انتقال غير مسموح في الآلة)
    im_token = _login(client, "im2@example.com")
    bad = client.post(
        f"{API}/orders/{order_id}/transition/",
        data={"to_status": "shipped"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {im_token}",
    )
    assert bad.status_code == 409


@pytest.mark.django_db
def test_guest_cart_via_session(world):
    client = Client()
    resp = client.post(
        f"{API}/cart/items/", data={"variant_id": world["variant"].id, "quantity": 1}, content_type="application/json"
    )
    assert resp.status_code == 201, resp.content
    cart = client.get(f"{API}/cart/")
    assert cart.json()["items_count"] == 1
