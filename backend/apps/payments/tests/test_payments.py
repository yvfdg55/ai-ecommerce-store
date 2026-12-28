"""اختبارات المدفوعات: عدم تكرار، توقيع Webhook، تأكيد ذرّي، استرداد محكوم."""

from __future__ import annotations

import json
import os
from decimal import Decimal

import pytest
from django.test import Client

from apps.accounts.models import Address, User
from apps.accounts.services import assign_role, ensure_roles
from apps.cart.services import add_item, get_or_create_cart
from apps.catalog.models import Product
from apps.catalog.services import create_product, create_variant
from apps.inventory.models import StockLevel
from apps.inventory.services import adjust_stock
from apps.orders.models import Order
from apps.orders.services import create_order_from_cart
from apps.payments.models import Payment, Refund, WebhookEvent
from apps.payments.services import initiate_payment
from integrations.payments import MockPaymentProvider

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


@pytest.fixture
def world(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm3@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im3@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="payer@example.com", password=PW)
    assign_role(actor=cust, target_user=cust, role_code="customer")
    fin = User.objects.create_user(email="fin@example.com", password=PW)
    assign_role(actor=fin, target_user=fin, role_code="finance_manager")
    product = create_product(actor=pm, name="سماعات", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=pm, product=product, sku="HP-001", price=Decimal("500.00"))
    adjust_stock(variant_id=variant.id, delta=4, reason="رصيد", actor=im)
    address = Address.objects.create(user=cust, recipient_name="دافع", phone="0100", city="جيزة", street="شارع ١")
    cart = get_or_create_cart(user=cust)
    add_item(cart=cart, variant_id=variant.id, quantity=2)
    order = create_order_from_cart(user=cust, cart=cart, shipping_address=address, idempotency_key="order-pay-1")
    return {"pm": pm, "im": im, "cust": cust, "fin": fin, "variant": variant, "order": order}


def _token(client, email):
    resp = client.post(f"{API}/accounts/login/", data={"email": email, "password": PW}, content_type="application/json")
    assert resp.status_code == 200, resp.content
    return resp.json()["access_token"]


def _signed_event(provider_payment_id, event_type="charge.succeeded", event_id="evt_1", amount="1000.00"):
    payload = {
        "id": event_id,
        "type": event_type,
        "data": {"payment_id": provider_payment_id, "amount": amount},
    }
    raw = json.dumps(payload).encode()
    signature = MockPaymentProvider().sign_payload(raw)
    return raw, signature


def _post_webhook(client, raw, signature):
    return client.post(
        f"{API}/payments/webhooks/mock/",
        data=raw,
        content_type="application/json",
        HTTP_X_SIGNATURE=signature,
    )


@pytest.mark.django_db
def test_initiate_payment_idempotent(world):
    p1 = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-1")
    p2 = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-1")
    assert p1.pk == p2.pk
    assert Payment.objects.count() == 1
    assert p1.status == Payment.STATUS_PENDING
    assert p1.provider_payment_id.startswith("mock_")


@pytest.mark.django_db
def test_initiate_payment_via_api_requires_ownership(world):
    client = Client()
    other = User.objects.create_user(email="stranger@example.com", password=PW)
    assign_role(actor=other, target_user=other, role_code="customer")
    token = _token(client, "stranger@example.com")
    resp = client.post(
        f"{API}/payments/orders/{world['order'].id}/initiate/",
        HTTP_AUTHORIZATION=f"Token {token}",
        HTTP_IDEMPOTENCY_KEY="pay-x",
    )
    assert resp.status_code == 404


@pytest.mark.django_db
def test_webhook_succeeded_confirms_stock_and_order(world):
    payment = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-2")
    raw, sig = _signed_event(payment.provider_payment_id)
    client = Client()
    resp = _post_webhook(client, raw, sig)
    assert resp.status_code == 200, resp.content
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_SUCCEEDED
    order = Order.objects.get(pk=world["order"].pk)
    assert order.status == Order.STATUS_PAID
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert (level.quantity_available, level.quantity_reserved) == (2, 0)


@pytest.mark.django_db
def test_webhook_bad_signature_rejected_no_effect(world):
    payment = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-3")
    raw, _sig = _signed_event(payment.provider_payment_id)
    client = Client()
    resp = _post_webhook(client, raw, "deadbeef" * 8)
    assert resp.status_code == 401
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_PENDING
    assert Order.objects.get(pk=world["order"].pk).status == Order.STATUS_PENDING
    assert WebhookEvent.objects.filter(signature_valid=False).exists()


@pytest.mark.django_db
def test_webhook_duplicate_delivery_no_double_effect(world):
    payment = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-4")
    raw, sig = _signed_event(payment.provider_payment_id, event_id="evt_dup")
    client = Client()
    assert _post_webhook(client, raw, sig).status_code == 200
    assert _post_webhook(client, raw, sig).status_code == 200  # إعادة نفس الحدث
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_SUCCEEDED
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert (level.quantity_available, level.quantity_reserved) == (2, 0)  # تأكيد مرة واحدة فقط
    assert WebhookEvent.objects.filter(provider_event_id="evt_dup").count() == 1


@pytest.mark.django_db
def test_webhook_failed_keeps_order_pending(world):
    payment = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-5")
    raw, sig = _signed_event(payment.provider_payment_id, event_type="charge.failed", event_id="evt_fail")
    client = Client()
    assert _post_webhook(client, raw, sig).status_code == 200
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_FAILED
    assert Order.objects.get(pk=world["order"].pk).status == Order.STATUS_PENDING
    level = StockLevel.objects.get(variant_id=world["variant"].id)
    assert level.quantity_reserved == 2  # الحجز باقٍ لفرصة دفع أخرى


@pytest.mark.django_db
def test_browser_claim_paid_is_ignored(world):
    # لا مسار يقبل حالة من المتصفح: محاولة فرض paid عبر انتقالات الموظفين مرفوضة للعميل
    client = Client()
    token = _token(client, "payer@example.com")
    resp = client.post(
        f"{API}/orders/{world['order'].id}/transition/",
        data={"to_status": "paid"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {token}",
    )
    assert resp.status_code == 403
    assert Order.objects.get(pk=world["order"].pk).status == Order.STATUS_PENDING


@pytest.mark.django_db
def test_refund_requires_finance_approval(world):
    payment = initiate_payment(order=world["order"], actor=world["cust"], idempotency_key="pay-6")
    raw, sig = _signed_event(payment.provider_payment_id, event_id="evt_ok")
    assert _post_webhook(Client(), raw, sig).status_code == 200
    client = Client()
    # العميل لا يطلب استردادًا ماليًا عبر مسار المدير المالي
    cust_token = _token(client, "payer@example.com")
    forbidden = client.post(
        f"{API}/payments/{payment.id}/refund-requests/",
        data={"amount": "100.00"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cust_token}",
    )
    assert forbidden.status_code == 403
    fin_token = _token(client, "fin@example.com")
    created = client.post(
        f"{API}/payments/{payment.id}/refund-requests/",
        data={"amount": "100.00", "reason": "تلف"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {fin_token}",
    )
    assert created.status_code == 201, created.content
    refund_id = created.json()["id"]
    decided = client.post(
        f"{API}/payments/refunds/{refund_id}/decision/",
        data={"approve": True},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {fin_token}",
    )
    assert decided.status_code == 200
    refund = Refund.objects.get(pk=refund_id)
    assert refund.status == Refund.STATUS_PROCESSED
    assert refund.provider_refund_id.startswith("mock_refund_")
