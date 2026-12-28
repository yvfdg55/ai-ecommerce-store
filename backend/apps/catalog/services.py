"""خدمات الكتالوج: إنشاء/تعديل منتجات ومتغيرات، بحث بسيط آمن.

البحث هنا نصي أساسي (icontains معامل) — البحث الدلالي/AI في مرحلته لاحقًا.
"""

from __future__ import annotations

import re
import unicodedata

from django.db import transaction
from django.db.models import Q

from apps.core.exceptions import BusinessError
from apps.core.services import audit, emit_outbox

from .models import Category, Product, ProductVariant

_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def slugify(text: str) -> str:
    """Slug لاتيني آمن من الاسم؛ العربية تُستبدل بشرائح مرقمة عند غياب بديل."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = _SLUG_RE.sub("-", ascii_text.lower()).strip("-")
    return slug[:140] or "item"


def unique_slug(model, base: str, *, instance_pk=None) -> str:
    slug = base
    counter = 2
    qs = model.objects.all()
    if instance_pk:
        qs = qs.exclude(pk=instance_pk)
    while qs.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


@transaction.atomic
def create_category(*, actor, name: str, slug: str | None = None, parent_id=None, **extra) -> Category:
    category = Category(
        name=name,
        slug=unique_slug(Category, slugify(slug or name)),
        parent_id=parent_id,
        **{k: v for k, v in extra.items() if k in {"description", "sort_order", "is_active"}},
    )
    category.clean()
    category.save()
    audit(
        actor_type="user",
        actor_id=str(actor.id),
        action="category.created",
        entity_type="category",
        entity_id=str(category.id),
    )
    return category


@transaction.atomic
def create_product(
    *, actor, name: str, slug: str | None = None, category_id=None, status: str = Product.STATUS_DRAFT, **extra
) -> Product:
    product = Product(
        name=name,
        slug=unique_slug(Product, slugify(slug or name)),
        category_id=category_id,
        status=status,
        created_by=actor,
        **{
            k: v
            for k, v in extra.items()
            if k in {"short_description", "description", "is_featured", "seo_title", "seo_description", "attributes"}
        },
    )
    product.save()
    audit(
        actor_type="user",
        actor_id=str(actor.id),
        action="product.created",
        entity_type="product",
        entity_id=str(product.id),
    )
    emit_outbox(
        aggregate_type="product",
        aggregate_id=str(product.id),
        event_type="product.created",
        payload={"product_id": product.id},
    )
    return product


@transaction.atomic
def create_variant(*, actor, product: Product, sku: str, price, **extra) -> ProductVariant:
    sku = sku.strip().upper()
    if ProductVariant.objects.filter(sku__iexact=sku).exists():
        raise BusinessError("SKU مستخدم مسبقًا", code="sku_taken", status=409)
    variant = ProductVariant(product=product, sku=sku, price=price, **extra)
    variant.clean()
    variant.save()
    audit(
        actor_type="user",
        actor_id=str(actor.id),
        action="variant.created",
        entity_type="variant",
        entity_id=str(variant.id),
        metadata={"sku": sku},
    )
    return variant


def search_products(*, query: str = "", category_id=None, only_active: bool = True):
    """بحث آمن بلا SQL خام — معامل ORM فقط (SEC-APP-01)."""
    qs = Product.objects.filter(deleted_at__isnull=True).select_related("category").prefetch_related("variants")
    if only_active:
        qs = qs.filter(status=Product.STATUS_ACTIVE)
    if category_id:
        qs = qs.filter(category_id=category_id)
    if query.strip():
        qs = qs.filter(
            Q(name__icontains=query) | Q(short_description__icontains=query) | Q(description__icontains=query)
        )
    return qs.distinct()
