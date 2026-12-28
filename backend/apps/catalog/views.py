"""عروض الكتالوج: قراءة عامة للنشط، كتابة لمدير المنتجات فقط."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_PRODUCT, HasRole
from apps.core.services import audit, emit_outbox

from .models import Category, Product
from .serializers import (
    CategoryCreateSerializer,
    CategorySerializer,
    ProductCreateSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    VariantCreateSerializer,
)
from .services import create_category, create_product, create_variant, search_products, slugify, unique_slug


class CategoryListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [HasRole()]
        return [AllowAny()]

    authentication_classes = [TokenAuthentication]
    required_roles = [ROLE_PRODUCT]

    def get(self, request):
        qs = Category.objects.filter(is_active=True, deleted_at__isnull=True)
        return Response(CategorySerializer(qs, many=True).data)

    def post(self, request):
        serializer = CategoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = create_category(actor=request.user, **serializer.validated_data)
        return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)


class ProductListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        query = request.query_params.get("q", "")
        category_id = request.query_params.get("category")
        qs = search_products(query=query, category_id=category_id or None, only_active=True)
        return Response(ProductSerializer(qs, many=True, context={"request": request}).data)


class ProductManagementListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_PRODUCT]

    def get(self, request):
        qs = Product.objects.filter(deleted_at__isnull=True).select_related("category").prefetch_related("variants")
        return Response(ProductSerializer(qs, many=True, context={"request": request}).data)


class ProductDetailView(APIView):
    authentication_classes = [TokenAuthentication]

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [HasRole()]

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk, status=Product.STATUS_ACTIVE, deleted_at__isnull=True)
        return Response(ProductSerializer(product, context={"request": request}).data)

    def _managed_product(self, pk):
        return get_object_or_404(Product, pk=pk, deleted_at__isnull=True)

    def patch(self, request, pk):
        product = self._managed_product(pk)
        serializer = ProductUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        changes = dict(serializer.validated_data)
        if "name" in changes and not changes["name"].strip():
            return Response({"name": ["هذا الحقل مطلوب"]}, status=status.HTTP_400_BAD_REQUEST)
        if "slug" in changes:
            changes["slug"] = unique_slug(Product, slugify(changes["slug"] or changes.get("name", product.name)), instance_pk=product.pk)
        if "category_id" in changes:
            product.category_id = changes.pop("category_id")
        for field, value in changes.items():
            setattr(product, field, value)
        product.save()
        audit(actor_type="user", actor_id=str(request.user.id), action="product.updated", entity_type="product", entity_id=str(product.id))
        return Response(ProductSerializer(product, context={"request": request}).data)

    put = patch

    def delete(self, request, pk):
        product = self._managed_product(pk)
        product.soft_delete()
        audit(actor_type="user", actor_id=str(request.user.id), action="product.deleted", entity_type="product", entity_id=str(product.id))
        emit_outbox(aggregate_type="product", aggregate_id=str(product.id), event_type="product.deleted", payload={"product_id": product.id})
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_PRODUCT]

    def post(self, request):
        serializer = ProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = create_product(actor=request.user, **serializer.validated_data)
        return Response(ProductSerializer(product, context={"request": request}).data, status=status.HTTP_201_CREATED)


class VariantCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_PRODUCT]

    def post(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id, deleted_at__isnull=True)
        serializer = VariantCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        variant = create_variant(actor=request.user, product=product, **serializer.validated_data)
        from .serializers import VariantAdminSerializer

        return Response(VariantAdminSerializer(variant).data, status=status.HTTP_201_CREATED)
