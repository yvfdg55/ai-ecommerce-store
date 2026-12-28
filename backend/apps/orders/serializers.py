"""مسلسلات الطلبات — المجاميع من الخادم، والعميل يرى طلباته فقط."""

from __future__ import annotations

from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["id", "product_name_snapshot", "variant_sku_snapshot", "unit_price", "quantity", "line_total"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "subtotal",
            "discount_total",
            "shipping_total",
            "tax_total",
            "grand_total",
            "currency",
            "shipping_address_snapshot",
            "items",
            "placed_at",
            "paid_at",
            "cancelled_at",
        ]
        read_only_fields = fields


class OrderHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["id", "from_status", "to_status", "reason", "created_at"]


class CreateOrderSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(min_value=1)
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class TransitionSerializer(serializers.Serializer):
    to_status = serializers.CharField(max_length=20)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
