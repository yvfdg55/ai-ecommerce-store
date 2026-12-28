"""مسلسلات المدفوعات — لا بيانات بطاقة في أي حقل (SEC-PAY-01)."""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Payment, Refund


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "provider",
            "provider_payment_id",
            "amount",
            "currency",
            "status",
            "checkout_url",
            "failure_reason",
            "paid_at",
            "created_at",
        ]
        read_only_fields = fields


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "payment", "amount", "reason", "status", "provider_refund_id", "created_at"]
        read_only_fields = fields


class InitiatePaymentSerializer(serializers.Serializer):
    # لا مبلغ ولا حالة من العميل — الخادم يقرأهما من الطلب والمزود
    pass


class RefundRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class RefundDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
