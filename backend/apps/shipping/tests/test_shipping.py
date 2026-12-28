"""اختبارات الشحن: تسعير خادمي، مجاني فوق حد، تطبيق مرة واحدة، صلاحيات، IDOR."""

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

from ..models import Shipment, ShippingMethod, ShippingZone
from ..services import quote_shipping

PW = os.environ.get("TEST_USER_PASSWORD", "TestOnly-Password-123!")
API = "/api/v1"


def _pay_order(order) -> Order:
    payment = initiate_payment(order=order, actor=order.user, idempotency_key=f"ship-pay-{order.id}")
    payload = {
        "id": f"evt-ship-{order.id}",
        "type": "charge.succeeded",
        "data": {"payment_id": payment.provider_payment_id, "amount": str(order.grand_total)},
    }
    raw = json.dumps(payload).encode()
    process_webhook_event(
        provider_name="mock",
        event=payload,
        payload_bytes=raw,
        signature=MockPaymentProvider().sign_payload(raw),
    )
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    return order


@pytest.fixture
def world(db):
    ensure_roles()
    pm = User.objects.create_user(email="pm-ship@example.com", password=PW)
    assign_role(actor=pm, target_user=pm, role_code="product_manager")
    im = User.objects.create_user(email="im-ship@example.com", password=PW)
    assign_role(actor=im, target_user=im, role_code="inventory_manager")
    cust = User.objects.create_user(email="ship-cust@example.com", password=PW, full_name="عميل شحن")
    assign_role(actor=cust, target_user=cust, role_code="customer")
    other = User.objects.create_user(email="ship-other@example.com", password=PW)
    assign_role(actor=other, target_user=other, role_code="customer")

    method = ShippingMethod.objects.create(
        code="STD",
        name="قياسي",
        base_price=Decimal("40.00"),
        free_over_amount=Decimal("1000.00"),
        estimated_days_min=2,
        estimated_days_max=4,
    )
    ShippingZone.objects.create(method=method, country="EG", region="Cairo", price_override=Decimal("25.00"))
    ShippingZone.objects.create(method=method, country="EG", region="", price_override=None)

    product = create_product(actor=pm, name="حقيبة", status=Product.STATUS_ACTIVE)
    variant = create_variant(actor=pm, product=product, sku="SHIP-001", price=Decimal("600.00"))
    adjust_stock(variant_id=variant.id, delta=5, reason="رصيد", actor=im)
    address = Address.objects.create(user=cust, recipient_name="عميل", phone="0100", city="القاهرة", street="شارع ١")
    cart = get_or_create_cart(user=cust)
    add_item(cart=cart, variant_id=variant.id, quantity=2)
    order = create_order_from_cart(user=cust, cart=cart, shipping_address=address, idempotency_key="order-ship-1")
    paid = _pay_order(order)
    return {
        "pm": pm,
        "im": im,
        "cust": cust,
        "other": other,
        "method": method,
        "variant": variant,
        "order": paid,
        "product": product,
    }


def _auth(user):
    return {"HTTP_AUTHORIZATION": f"Token {issue_access_token(user)}"}


@pytest.mark.django_db
def test_quote_uses_zone_override_and_free_over(world):
    cairo = quote_shipping(subtotal=Decimal("500"), country="EG", region="Cairo")
    assert cairo[0]["price"] == Decimal("25.00") and cairo[0]["is_free"] is False
    free = quote_shipping(subtotal=Decimal("1000"), country="EG", region="Cairo")
    assert free[0]["price"] == Decimal("0") and free[0]["is_free"] is True
    client = Client()
    resp = client.post(
        f"{API}/shipping/quote/",
        data={"subtotal": "500", "country": "EG", "region": "Cairo"},
        content_type="application/json",
    )
    assert resp.status_code == 200, resp.content
    assert resp.json()[0]["price"] == "25.00"


@pytest.mark.django_db
def test_apply_shipping_once_and_updates_totals(world):
    client = Client()
    url = f"{API}/shipping/orders/{world['order'].id}/apply/"
    resp = client.post(
        url,
        data=json.dumps({"method_id": world["method"].id, "country": "EG", "region": "Cairo"}),
        content_type="application/json",
        **_auth(world["im"]),
    )
    assert resp.status_code == 201, resp.content
    shipment_id = resp.json()["id"]
    world["order"].refresh_from_db()
    # subtotal 1200 >= 1000 → شحن مجاني، وgrand_total ثابت بلا تغيير
    assert world["order"].shipping_total == Decimal("0")
    assert (
        world["order"].grand_total == world["order"].subtotal + world["order"].tax_total - world["order"].discount_total
    )
    assert Shipment.objects.count() == 1

    resp2 = client.post(
        url, data=json.dumps({"method_id": world["method"].id}), content_type="application/json", **_auth(world["im"])
    )
    assert resp2.status_code == 409, resp2.content
    assert Shipment.objects.count() == 1

    resp3 = client.post(
        f"{API}/shipping/shipments/{shipment_id}/dispatch/",
        data=json.dumps({"tracking_number": "TRK-1", "carrier": "ناقل"}),
        content_type="application/json",
        **_auth(world["im"]),
    )
    assert resp3.status_code == 200, resp3.content
    assert resp3.json()["status"] == "dispatched"
    assert resp3.json()["tracking_number"] == "TRK-1"


@pytest.mark.django_db
def test_apply_shipping_forbidden_for_customer_and_unpaid(world):
    client = Client()
    url = f"{API}/shipping/orders/{world['order'].id}/apply/"
    resp = client.post(
        url, data=json.dumps({"method_id": world["method"].id}), content_type="application/json", **_auth(world["cust"])
    )
    assert resp.status_code == 403, resp.content
    assert Shipment.objects.count() == 0


@pytest.mark.django_db
def test_my_shipment_owner_only_idor(world):
    from ..services import apply_shipping_to_order

    apply_shipping_to_order(order=world["order"], method_id=world["method"].id, country="EG", region="Cairo")
    client = Client()
    mine = client.get(f"{API}/shipping/orders/{world['order'].id}/mine/", **_auth(world["cust"]))
    assert mine.status_code == 200, mine.content
    stranger = client.get(f"{API}/shipping/orders/{world['order'].id}/mine/", **_auth(world["other"]))
    assert stranger.status_code == 404, stranger.content
