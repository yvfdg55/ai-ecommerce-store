"""اختبارات التحليلات: تنقية بيانات الحدث، وتقارير مجمّعة بصلاحيات."""

from __future__ import annotations

import json
import os
from decimal import Decimal

import pytest
from django.test import Client

from apps.accounts.models import Address, User
from apps.accounts.services import assign_role, ensure_roles, issue_access_token
from apps.cart.services import add_item, get_or_create_cart
from apps.catalog.models import Product
from apps.catalog.services import create_product, create_variant
from apps.inventory.services import adjust_stock
from apps.orders.services import create_order_from_cart
from apps.payments.services import initiate_payment, process_webhook_event
from integrations.payments import MockPaymentProvider

from ..models import UserEvent
from ..services import record_event, sales_summary

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def world(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm-an@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im-an@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="an-cust@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    fin = User.objects.create_user(email="fin-an@example.com", password=PW)
    assign_role(actor=fin, target_user=fin, role_code="finance_manager")
    product = create_product(actor=pm, name="لوحة مفاتيح", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=pm, product=product, sku="AN-001", price=Decimal("250.00"))
    adjust_stock(variant_id=variant.id, delta=4, reason="رصيد", actor=im)
    address = Address.objects.create(user=cust, recipient_name="عميل", phone="0100", city="إسكندرية", street="شارع ٣")
    cart = get_or_create_cart(user=cust)
    add_item(cart=cart, variant_id=variant.id, quantity=1)
    order = create_order_from_cart(user=cust, cart=cart, shipping_address=address, idempotency_key="order-an-1")
    payment = initiate_payment(order=order, actor=cust, idempotency_key="pay-an-1")
    payload = {
        "id": "evt-an-1",
        "type": "charge.succeeded",
        "data": {"payment_id": payment.provider_payment_id, "amount": str(order.grand_total)},
    }
    raw = json.dumps(payload).encode()
    process_webhook_event(
        provider_name="mock", event=payload, payload_bytes=raw, signature=MockPaymentProvider().sign_payload(raw)
    )
    return {"cust": cust, "fin": fin, "product": product}


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_record_event_sanitizes_metadata_and_hashes_query(world):
    event = record_event(
        event_type="search",
        search_query="سماعات سرية",
        metadata={"source": "home", "password": "should-drop", "card": "4111"},
    )
    assert event.metadata == {"source": "home"}
    assert event.search_query_hash and "سماعات" not in event.search_query_hash


@pytest.mark.django_db
def test_record_event_api_anonymous_and_typed(world):
    client = Client()
    ok = client.post(
        f"{API}/analytics/events/",
        data=json.dumps({"event_type": "page_view", "session_key": "s1"}),
        content_type="application/json",
    )
    assert ok.status_code == 201, ok.content
    bad = client.post(
        f"{API}/analytics/events/", data=json.dumps({"event_type": "hack_attempt"}), content_type="application/json"
    )
    assert bad.status_code == 400, bad.content
    assert UserEvent.objects.filter(event_type="page_view").count() == 1


@pytest.mark.django_db
def test_sales_reports_finance_only_and_bad_days_safe(world):
    summary = sales_summary(days=30)
    assert summary["orders"] == 1 and summary["revenue"] is not None
    client = Client()
    denied = client.get(f"{API}/analytics/reports/sales-summary/", **_auth(world["cust"]))
    assert denied.status_code == 403, denied.content
    ok = client.get(f"{API}/analytics/reports/sales-summary/?days=abc", **_auth(world["fin"]))
    assert ok.status_code == 200, ok.content
    assert ok.json()["days"] == 30
    top = client.get(f"{API}/analytics/reports/top-products/", **_auth(world["fin"]))
    assert top.status_code == 200 and top.json()[0]["product_id"] == world["product"].id
