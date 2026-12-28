"""عروض الكتالوج: قراءة عامة للنشط، كتابة لمدير المنتجات فقط."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_PRODUCT, HasRole

from .models import Category, Product
from .serializers import (
    CategoryCreateSerializer,
    CategorySerializer,
    ProductCreateSerializer,
    ProductSerializer,
    VariantCreateSerializer,
)
from .services import create_category, create_product, create_variant, search_products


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


class ProductDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk, status=Product.STATUS_ACTIVE, deleted_at__isnull=True)
        return Response(ProductSerializer(product, context={"request": request}).data)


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
