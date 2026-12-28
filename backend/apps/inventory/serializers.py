"""مسلسلات المخزون."""

from __future__ import annotations

from rest_framework import serializers

from .models import StockLevel, StockMovement, StockReservation


class StockLevelSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)

    class Meta:
        model = StockLevel
        fields = [
            "id",
            "variant",
            "sku",
            "quantity_available",
            "quantity_reserved",
            "low_stock_threshold",
            "is_low_stock",
        ]


class StockMovementSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "variant",
            "sku",
            "movement_type",
            "quantity_delta",
            "balance_available_after",
            "balance_reserved_after",
            "reference_type",
            "reference_id",
            "reason",
            "created_at",
        ]


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockReservation
        fields = ["id", "variant", "quantity", "status", "reference_type", "reference_id", "expires_at"]


class AdjustSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    delta = serializers.IntegerField()
    reason = serializers.CharField(max_length=255)
