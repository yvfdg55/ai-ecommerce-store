"""عروض المدفوعات: بدء للمالك، Webhook موقّع، استرداد للمدير المالي."""

from __future__ import annotations

import json

from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import ROLE_FINANCE, HasRole
from apps.orders.models import Order

from .models import Payment, Refund
from .serializers import PaymentSerializer, RefundDecisionSerializer, RefundRequestSerializer, RefundSerializer
from .services import decide_refund, initiate_payment, process_webhook_event, request_refund


class InitiatePaymentView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment"

    def post(self, request, order_id):
        order = get_object_or_404(Order, pk=order_id, user=request.user)
        idempotency_key = request.headers.get("Idempotency-Key", "")
        if not idempotency_key:
            return Response({"detail": "مفتاح عدم التكرار مطلوب", "code": "missing_idempotency_key"}, status=400)
        payment = initiate_payment(order=order, actor=request.user, idempotency_key=idempotency_key)
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class MyPaymentsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Payment.objects.filter(order__user=request.user)
        return Response(PaymentSerializer(qs, many=True).data)


@method_decorator(csrf_exempt, name="dispatch")
class WebhookView(APIView):
    """Webhook المزود: بلا جلسة، والتوقيع على الحمولة الخام شرط القبول."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, provider):
        payload_bytes = request.body or b""
        signature = request.headers.get("X-Signature", "") or request.headers.get("HTTP_X_SIGNATURE", "")
        try:
            event = json.loads(payload_bytes.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return Response({"detail": "حمولة غير صالحة", "code": "invalid_payload"}, status=400)
        if not isinstance(event, dict):
            return Response({"detail": "حمولة غير صالحة", "code": "invalid_payload"}, status=400)
        record = process_webhook_event(
            provider_name=provider, event=event, payload_bytes=payload_bytes, signature=signature
        )
        if not record.signature_valid:
            return Response({"detail": "توقيع غير صالح", "code": "invalid_signature"}, status=401)
        return Response({"status": "processed" if record.processed else "recorded"})


class RefundRequestView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE]

    def post(self, request, payment_id):
        serializer = RefundRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = get_object_or_404(Payment, pk=payment_id)
        refund = request_refund(payment=payment, actor=request.user, **serializer.validated_data)
        return Response(RefundSerializer(refund).data, status=status.HTTP_201_CREATED)


class RefundDecisionView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE]

    def post(self, request, refund_id):
        serializer = RefundDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refund = get_object_or_404(Refund, pk=refund_id)
        refund = decide_refund(refund=refund, approve=serializer.validated_data["approve"], actor=request.user)
        return Response(RefundSerializer(refund).data)
