"""اختبارات التقييمات: شراء موثّق، منع التكرار، إشراف، وعدم تسريب البريد."""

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
from apps.orders.models import Order
from apps.orders.services import create_order_from_cart
from apps.payments.services import initiate_payment, process_webhook_event
from integrations.payments import MockPaymentProvider

from ..models import Review

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


def _pay(order) -> Order:
    payment = initiate_payment(order=order, actor=order.user, idempotency_key=f"rev-pay-{order.id}")
    payload = {
        "id": f"evt-rev-{order.id}",
        "type": "charge.succeeded",
        "data": {"payment_id": payment.provider_payment_id, "amount": str(order.grand_total)},
    }
    raw = json.dumps(payload).encode()
    process_webhook_event(
        provider_name="mock", event=payload, payload_bytes=raw, signature=MockPaymentProvider().sign_payload(raw)
    )
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    return order


@pytest.fixture
def world(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm-rev@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im-rev@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="rev-cust@example.com", password=PW, full_name="مشترٍ موثّق")
    assign_role(actor=cust, target_user=cust, role_code="customer")
    support = User.objects.create_user(email="sup-rev@example.com", password=PW)
    assign_role(actor=support, target_user=support, role_code="support_agent")
    stranger = User.objects.create_user(email="rev-stranger@example.com", password=PW)
    assign_role(actor=stranger, target_user=stranger, role_code="customer")

    product = create_product(actor=pm, name="سماعات لاسلكية", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=pm, product=product, sku="REV-001", price=Decimal("300.00"))
    adjust_stock(variant_id=variant.id, delta=3, reason="رصيد", actor=im)
    address = Address.objects.create(user=cust, recipient_name="مشترٍ", phone="0100", city="جيزة", street="شارع ٢")
    cart = get_or_create_cart(user=cust)
    add_item(cart=cart, variant_id=variant.id, quantity=1)
    order = create_order_from_cart(user=cust, cart=cart, shipping_address=address, idempotency_key="order-rev-1")
    _pay(order)
    return {"cust": cust, "support": support, "stranger": stranger, "product": product}


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_verified_purchase_review_pending_then_moderated_public(world):
    client = Client()
    pid = world["product"].id
    resp = client.post(
        f"{API}/reviews/products/{pid}/create/",
        data=json.dumps({"rating": 5, "title": "ممتاز", "body": "جودة عالية"}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert resp.status_code == 201, resp.content
    review = Review.objects.get()
    assert review.status == Review.STATUS_PENDING and review.is_verified_purchase is True

    # قبل الإشراف: غير منشور للعامة
    pub = client.get(f"{API}/reviews/products/{pid}/")
    assert pub.json()["count"] == 0

    mod = client.post(
        f"{API}/reviews/{review.id}/moderate/",
        data=json.dumps({"approve": True}),
        content_type="application/json",
        **_auth(world["support"]),
    )
    assert mod.status_code == 200, mod.content
    pub2 = client.get(f"{API}/reviews/products/{pid}/")
    body = pub2.json()
    assert body["count"] == 1 and body["average"] == "5.0"
    assert body["results"][0]["author_name"] == "مشترٍ موثّق"
    assert "rev-cust@example.com" not in pub2.content.decode()


@pytest.mark.django_db
def test_unverified_and_duplicate_review_rejected(world):
    client = Client()
    pid = world["product"].id
    bad = client.post(
        f"{API}/reviews/products/{pid}/create/",
        data=json.dumps({"rating": 4}),
        content_type="application/json",
        **_auth(world["stranger"]),
    )
    assert bad.status_code == 403, bad.content

    ok = client.post(
        f"{API}/reviews/products/{pid}/create/",
        data=json.dumps({"rating": 4}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert ok.status_code == 201, ok.content
    dup = client.post(
        f"{API}/reviews/products/{pid}/create/",
        data=json.dumps({"rating": 3}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert dup.status_code == 403, dup.content
    assert Review.objects.count() == 1


@pytest.mark.django_db
def test_moderation_requires_support_role(world):
    client = Client()
    pid = world["product"].id
    created = client.post(
        f"{API}/reviews/products/{pid}/create/",
        data=json.dumps({"rating": 2}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert created.status_code == 201, created.content
    review = Review.objects.get()
    resp = client.post(
        f"{API}/reviews/{review.id}/moderate/",
        data=json.dumps({"approve": True}),
        content_type="application/json",
        **_auth(world["cust"]),
    )
    assert resp.status_code == 403, resp.content
    review.refresh_from_db()
    assert review.status == Review.STATUS_PENDING
