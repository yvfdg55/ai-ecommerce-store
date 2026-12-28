"""عروض الشحن: تسعير عام، تطبيق للموظفين، تتبع للمالك."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_ADMIN, ROLE_INVENTORY, HasRole
from apps.orders.models import Order

from .models import Shipment
from .serializers import ApplyShippingSerializer, DispatchSerializer, QuoteSerializer, ShipmentSerializer
from .services import apply_shipping_to_order, dispatch_shipment, quote_shipping


class ShippingQuoteView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = QuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quotes = quote_shipping(**serializer.validated_data)
        return Response(
            [
                {
                    "method_id": q["method_id"],
                    "code": q["code"],
                    "name": q["name"],
                    "price": str(q["price"]),
                    "is_free": q["is_free"],
                    "estimated_days_min": q["estimated_days_min"],
                    "estimated_days_max": q["estimated_days_max"],
                }
                for q in quotes
            ]
        )


class ApplyShippingView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY, ROLE_ADMIN]

    def post(self, request, order_id):
        serializer = ApplyShippingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(Order, pk=order_id)
        shipment = apply_shipping_to_order(order=order, **serializer.validated_data)
        return Response(ShipmentSerializer(shipment).data, status=status.HTTP_201_CREATED)


class DispatchShipmentView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY]

    def post(self, request, shipment_id):
        serializer = DispatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shipment = get_object_or_404(Shipment, pk=shipment_id)
        shipment = dispatch_shipment(shipment=shipment, actor=request.user, **serializer.validated_data)
        return Response(ShipmentSerializer(shipment).data)


class MyShipmentView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        shipment = get_object_or_404(Shipment, order_id=order_id, order__user=request.user)
        return Response(ShipmentSerializer(shipment).data)
