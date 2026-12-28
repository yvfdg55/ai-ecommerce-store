"""مسلسلات الشحن."""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Shipment, ShippingMethod


class ShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingMethod
        fields = [
            "id",
            "code",
            "name",
            "description",
            "base_price",
            "free_over_amount",
            "estimated_days_min",
            "estimated_days_max",
        ]


class ShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = [
            "id",
            "order",
            "method",
            "tracking_number",
            "carrier",
            "status",
            "cost",
            "dispatched_at",
            "delivered_at",
            "created_at",
        ]
        read_only_fields = fields


class QuoteSerializer(serializers.Serializer):
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    country = serializers.CharField(max_length=2, required=False, default="EG")
    region = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class ApplyShippingSerializer(serializers.Serializer):
    method_id = serializers.IntegerField(min_value=1)
    country = serializers.CharField(max_length=2, required=False, default="EG")
    region = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class DispatchSerializer(serializers.Serializer):
    tracking_number = serializers.CharField(max_length=64)
    carrier = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
