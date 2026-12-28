"""مسلسلات التسويق."""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Campaign, Coupon


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "description",
            "discount_type",
            "discount_value",
            "min_order_amount",
            "max_discount_amount",
            "starts_at",
            "ends_at",
            "usage_limit",
            "used_count",
            "per_user_limit",
            "is_active",
        ]
        read_only_fields = ["id", "used_count"]


class CampaignSerializer(serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = ["id", "name", "channel", "subject", "body", "status", "scheduled_at", "sent_at", "created_at"]
        read_only_fields = ["id", "created_at", "sent_at"]


class ValidateCouponSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
