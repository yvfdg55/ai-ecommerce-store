"""نماذج الكتالوج: تصنيفات ومنتجات ومتغيرات (SKU) وصور وسمات.

السعر وسعر التكلفة هنا؛ الكمية والحجز في inventory فقط (حدود الوحدات).
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel


class Category(SoftDeleteModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, db_index=True)
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children")
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "تصنيف"

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        if self.parent_id and self.pk and self.parent_id == self.pk:
            raise ValidationError("التصنيف لا يمكن أن يكون أبًا لنفسه")
        super().clean()


class Product(SoftDeleteModel):
    STATUS_DRAFT = "draft"
    STATUS_ACTIVE = "active"
    STATUS_ARCHIVED = "archived"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "مسودة"),
        (STATUS_ACTIVE, "نشط"),
        (STATUS_ARCHIVED, "مؤرشف"),
    ]

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, db_index=True)
    short_description = models.CharField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True)
    is_featured = models.BooleanField(default=False)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)
    attributes = models.JSONField(default=dict, blank=True)  # سمات حرة منقّاة
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="products_created"
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return self.name

    @property
    def is_published(self) -> bool:
        return self.status == self.STATUS_ACTIVE and self.deleted_at is None


class ProductVariant(SoftDeleteModel):
    """متغير قابل للبيع — المخزون يُدار في inventory عبر FK هنا."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=64, unique=True, db_index=True)
    name = models.CharField(max_length=150, blank=True)
    option_values = models.JSONField(default=dict, blank=True)  # {"المقاس": "L", "اللون": "أسود"}
    price = models.DecimalField(max_digits=12, decimal_places=2)
    compare_at_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    barcode = models.CharField(max_length=64, blank=True, db_index=True)

    class Meta:
        ordering = ["sku"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="variant_price_nonnegative"),
            models.CheckConstraint(
                condition=models.Q(compare_at_price__isnull=True) | models.Q(compare_at_price__gte=0),
                name="variant_compare_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.sku} - {self.price}"

    def clean(self) -> None:
        if self.compare_at_price is not None and self.compare_at_price < self.price:
            raise ValidationError("سعر المقارنة لا يمكن أن يكون أقل من السعر")
        super().clean()

    @property
    def display_name(self) -> str:
        if self.name:
            return self.name
        opts = " / ".join(f"{v}" for v in self.option_values.values()) if self.option_values else ""
        return f"{self.product.name} {opts}".strip()


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/")
    alt_text = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["product"],
                condition=models.Q(is_primary=True),
                name="unique_primary_image_per_product",
            )
        ]

    def __str__(self) -> str:
        return f"صورة {self.product_id}:{self.sort_order}"
