"""عروض المخزون: قراءة وتسوية لمسؤول المخزون (والمدير)، والحركات للقراءة فقط."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_ADMIN, ROLE_INVENTORY, HasRole

from .models import StockLevel, StockMovement
from .serializers import AdjustSerializer, StockLevelSerializer, StockMovementSerializer
from .services import adjust_stock


class StockLevelListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY, ROLE_ADMIN]

    def get(self, request):
        qs = StockLevel.objects.select_related("variant").all()[:500]
        return Response(StockLevelSerializer(qs, many=True).data)


class StockAdjustView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY]

    def post(self, request):
        serializer = AdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        movement = adjust_stock(actor=request.user, **serializer.validated_data)
        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class StockMovementListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY, ROLE_ADMIN]

    def get(self, request):
        variant_id = request.query_params.get("variant")
        qs = StockMovement.objects.select_related("variant")
        if variant_id:
            qs = qs.filter(variant_id=variant_id)
        return Response(StockMovementSerializer(qs[:200], many=True).data)


class VariantStockView(APIView):
    """توفر متغير واحد — عام للقراءة (كمية متاحة فقط، بلا تفاصيل داخلية)."""

    authentication_classes = []
    permission_classes = []

    def get(self, request, variant_id):
        level = get_object_or_404(StockLevel, variant_id=variant_id)
        return Response(
            {
                "variant_id": variant_id,
                "available": level.quantity_available,
                "in_stock": level.quantity_available > 0,
            }
        )
