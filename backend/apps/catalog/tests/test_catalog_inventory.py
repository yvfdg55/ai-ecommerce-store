"""اختبارات الكتالوج والمخزون: صلاحيات، SKU، حجز ذرّي، منع بيع زائد."""

from __future__ import annotations

import os
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import assign_role, ensure_roles
from apps.catalog.models import Product
from apps.catalog.services import create_product, create_variant
from apps.core.exceptions import BusinessError, InsufficientStock
from apps.inventory.models import StockLevel, StockMovement, StockReservation
from apps.inventory.services import (
    adjust_stock,
    confirm_reservations,
    expire_stale_reservations,
    release_reservations,
    reserve_stock,
)

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def staff(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="cu@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    return {"pm": pm, "im": im, "cust": cust}


def _token(client, email):
    resp = client.post(f"{API}/accounts/login/", data={"email": email, "password": PW}, content_type="application/json")
    return resp.json()["access_token"]


@pytest.fixture
def variant_with_stock(db, staff):
    product = create_product(actor=staff["pm"], name="قميص", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=staff["pm"], product=product, sku="SHIRT-001", price=Decimal("250.00"))
    adjust_stock(variant_id=variant.id, delta=10, reason="رصيد افتتاحي", actor=staff["im"])
    return variant


@pytest.mark.django_db
def test_customer_cannot_create_product_but_manager_can(db, staff):
    client = Client()
    cust_token = _token(client, "cu@example.com")
    resp = client.post(
        f"{API}/catalog/products/create/",
        data={"name": "محاولة"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cust_token}",
    )
    assert resp.status_code == 403
    pm_token = _token(client, "pm@example.com")
    ok = client.post(
        f"{API}/catalog/products/create/",
        data={"name": "منتج جديد", "status": "draft"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {pm_token}",
    )
    assert ok.status_code == 201, ok.content


@pytest.mark.django_db
def test_duplicate_sku_rejected(db, staff, variant_with_stock):
    with pytest.raises(BusinessError):
        create_variant(actor=staff["pm"], product=variant_with_stock.product, sku="shirt-001", price=Decimal("10"))


@pytest.mark.django_db
def test_active_product_public_draft_hidden(db, staff, variant_with_stock):
    client = Client()
    listing = client.get(f"{API}/catalog/products/")
    assert listing.status_code == 200
    names = [p["name"] for p in listing.json()]
    assert "قميص" in names
    draft = create_product(actor=staff["pm"], name="مسودة سرية", status=Product.STATUS_DRAFT)
    listing2 = client.get(f"{API}/catalog/products/")
    assert "مسودة سرية" not in [p["name"] for p in listing2.json()]
    assert client.get(f"{API}/catalog/products/{draft.id}/").status_code == 404


@pytest.mark.django_db
def test_reserve_confirm_flow(db, variant_with_stock):
    reservations = reserve_stock(
        items=[{"variant_id": variant_with_stock.id, "quantity": 3}],
        reference_type="order",
        reference_id="O-1",
    )
    assert len(reservations) == 1
    level = StockLevel.objects.get(variant_id=variant_with_stock.id)
    assert (level.quantity_available, level.quantity_reserved) == (7, 3)
    confirm_reservations(reference_type="order", reference_id="O-1")
    level.refresh_from_db()
    assert (level.quantity_available, level.quantity_reserved) == (7, 0)
    assert StockReservation.objects.get(reference_id="O-1").status == StockReservation.STATUS_CONFIRMED


@pytest.mark.django_db
def test_reserve_more_than_available_rejected_atomically(db, variant_with_stock):
    with pytest.raises(InsufficientStock):
        reserve_stock(
            items=[{"variant_id": variant_with_stock.id, "quantity": 999}],
            reference_type="order",
            reference_id="O-2",
        )
    level = StockLevel.objects.get(variant_id=variant_with_stock.id)
    assert (level.quantity_available, level.quantity_reserved) == (10, 0)
    assert not StockReservation.objects.filter(reference_id="O-2").exists()


@pytest.mark.django_db
def test_release_returns_stock(db, variant_with_stock):
    reserve_stock(
        items=[{"variant_id": variant_with_stock.id, "quantity": 4}], reference_type="cart", reference_id="C-1"
    )
    assert release_reservations(reference_type="cart", reference_id="C-1") == 1
    level = StockLevel.objects.get(variant_id=variant_with_stock.id)
    assert (level.quantity_available, level.quantity_reserved) == (10, 0)


@pytest.mark.django_db
def test_expire_stale_reservations(db, variant_with_stock):
    reserve_stock(
        items=[{"variant_id": variant_with_stock.id, "quantity": 2}], reference_type="cart", reference_id="C-2"
    )
    StockReservation.objects.filter(reference_id="C-2").update(expires_at=timezone.now() - timedelta(minutes=1))
    assert expire_stale_reservations() == 1
    level = StockLevel.objects.get(variant_id=variant_with_stock.id)
    assert (level.quantity_available, level.quantity_reserved) == (10, 0)
    assert StockReservation.objects.get(reference_id="C-2").status == StockReservation.STATUS_EXPIRED


@pytest.mark.django_db
def test_movements_append_only_and_balances(db, variant_with_stock):
    reserve_stock(
        items=[{"variant_id": variant_with_stock.id, "quantity": 1}], reference_type="order", reference_id="O-3"
    )
    moves = list(StockMovement.objects.filter(variant=variant_with_stock).order_by("created_at"))
    assert [m.movement_type for m in moves] == ["adjust", "reserve"]
    assert moves[-1].balance_available_after == 9
    assert moves[-1].balance_reserved_after == 1


@pytest.mark.django_db
def test_inventory_adjust_requires_inventory_role(db, staff, variant_with_stock):
    client = Client()
    pm_token = _token(client, "pm@example.com")
    resp = client.post(
        f"{API}/inventory/adjust/",
        data={"variant_id": variant_with_stock.id, "delta": 5, "reason": "x"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {pm_token}",
    )
    assert resp.status_code == 403
    im_token = _token(client, "im@example.com")
    ok = client.post(
        f"{API}/inventory/adjust/",
        data={"variant_id": variant_with_stock.id, "delta": 5, "reason": "دفعة جديدة"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {im_token}",
    )
    assert ok.status_code == 201
    assert StockLevel.objects.get(variant_id=variant_with_stock.id).quantity_available == 15


@pytest.mark.django_db
def test_public_stock_endpoint(db, variant_with_stock):
    client = Client()
    resp = client.get(f"{API}/inventory/variants/{variant_with_stock.id}/stock/")
    assert resp.status_code == 200
    assert resp.json()["available"] == 10
