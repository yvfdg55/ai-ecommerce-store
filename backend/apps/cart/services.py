"""خدمات السلة: سلة نشطة واحدة، إضافة بفحص توفر، الأسعار من الخادم دائمًا."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from apps.catalog.models import Product, ProductVariant
from apps.core.exceptions import BusinessError, InsufficientStock
from apps.inventory.services import get_availability

from .models import Cart, CartItem

MAX_QTY_PER_ITEM = 99


def get_or_create_cart(*, user=None, session_key: str = "") -> Cart:
    if user is not None:
        cart, _ = Cart.objects.get_or_create(user=user, is_active=True, defaults={"is_active": True})
        return cart
    if not session_key:
        raise BusinessError("سلة الزائر تحتاج معرّف جلسة", code="missing_session")
    cart, _ = Cart.objects.get_or_create(session_key=session_key, is_active=True, defaults={"is_active": True})
    return cart


@transaction.atomic
def add_item(*, cart: Cart, variant_id: int, quantity: int) -> CartItem:
    if quantity <= 0 or quantity > MAX_QTY_PER_ITEM:
        raise BusinessError("كمية غير صالحة", code="invalid_quantity")
    variant = (
        ProductVariant.objects.select_related("product")
        .filter(pk=variant_id, is_active=True, deleted_at__isnull=True, product__status=Product.STATUS_ACTIVE)
        .first()
    )
    if variant is None:
        raise BusinessError("المنتج غير متاح للشراء", code="variant_unavailable", status=404)
    existing = CartItem.objects.filter(cart=cart, variant=variant).first()
    current_qty = existing.quantity if existing else 0
    new_qty = current_qty + quantity
    if new_qty > MAX_QTY_PER_ITEM:
        raise BusinessError("تجاوز الحد الأقصى للكمية", code="quantity_limit")
    if new_qty > get_availability(variant.id):
        raise InsufficientStock("الكمية المطلوبة تتجاوز المتاح حاليًا")
    if existing is None:
        item = CartItem.objects.create(cart=cart, variant=variant, quantity=new_qty)
    else:
        existing.quantity = new_qty
        existing.save(update_fields=["quantity", "updated_at"])
        item = existing
    return item


@transaction.atomic
def set_quantity(*, cart: Cart, variant_id: int, quantity: int) -> CartItem | None:
    """ضبط كمية؛ صفر يعني حذف السطر."""
    if quantity < 0 or quantity > MAX_QTY_PER_ITEM:
        raise BusinessError("كمية غير صالحة", code="invalid_quantity")
    item = CartItem.objects.filter(cart=cart, variant_id=variant_id).first()
    if item is None:
        raise BusinessError("العنصر غير موجود في السلة", code="not_in_cart", status=404)
    if quantity == 0:
        item.delete()
        return None
    if quantity > get_availability(variant_id):
        raise InsufficientStock("الكمية المطلوبة تتجاوز المتاح حاليًا")
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item


def cart_totals(cart: Cart) -> dict:
    """المجموعات محسوبة خادميًا من أسعار قاعدة البيانات الحالية."""
    subtotal = Decimal("0")
    for item in cart.items.select_related("variant"):
        subtotal += item.variant.price * item.quantity
    return {"subtotal": subtotal, "items_count": cart.total_items}
