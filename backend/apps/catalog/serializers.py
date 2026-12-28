"""مسلسلات الكتالوج — أسعار من الخادم فقط، والتكلفة للموظفين المخولين."""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Category, Product, ProductImage, ProductVariant


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "sort_order", "is_active"]


class VariantPublicSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = ["id", "sku", "name", "option_values", "price", "compare_at_price", "is_active", "available"]

    def get_available(self, obj):
        from apps.inventory.services import get_availability

        return get_availability(obj.id)


class VariantAdminSerializer(VariantPublicSerializer):
    class Meta(VariantPublicSerializer.Meta):
        fields = VariantPublicSerializer.Meta.fields + ["cost_price", "weight_grams", "barcode"]


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "alt_text", "sort_order", "is_primary"]


class ProductSerializer(serializers.ModelSerializer):
    variants = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "short_description",
            "description",
            "category",
            "category_name",
            "status",
            "is_featured",
            "attributes",
            "variants",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_variants(self, obj):
        request = self.context.get("request")
        staff = bool(request and request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser))
        serializer_cls = VariantAdminSerializer if staff else VariantPublicSerializer
        return serializer_cls(
            obj.variants.filter(is_active=True, deleted_at__isnull=True), many=True, context=self.context
        ).data


class ProductCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    slug = serializers.SlugField(max_length=220, required=False, allow_blank=True)
    short_description = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    description = serializers.CharField(required=False, allow_blank=True, default="")
    category_id = serializers.IntegerField(required=False, allow_null=True)
    status = serializers.ChoiceField(choices=Product.STATUS_CHOICES, required=False, default=Product.STATUS_DRAFT)
    is_featured = serializers.BooleanField(required=False, default=False)
    attributes = serializers.DictField(required=False, default=dict)


class ProductUpdateSerializer(ProductCreateSerializer):
    name = serializers.CharField(max_length=200, required=False)
    slug = serializers.SlugField(max_length=220, required=False, allow_blank=True)


class VariantCreateSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=64)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    compare_at_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    cost_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    option_values = serializers.DictField(required=False, default=dict)
    weight_grams = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    barcode = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class CategoryCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    slug = serializers.SlugField(max_length=140, required=False, allow_blank=True)
    parent_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    sort_order = serializers.IntegerField(required=False, default=0, min_value=0)
