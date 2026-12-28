"""عروض الطلبات: إنشاء بلا تكرار، عرض للمالك، انتقالات للموظفين المخولين."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.cart.services import get_or_create_cart
from apps.core.permissions import ROLE_ADMIN, ROLE_INVENTORY, ROLE_SUPPORT, HasRole

from .models import Order
from .serializers import CreateOrderSerializer, OrderHistorySerializer, OrderSerializer, TransitionSerializer
from .services import create_order_from_cart, transition_order, user_orders

# من يحق له أي انتقال — العميل يلغي طلبه المعلق فقط عبر مسار منفصل أدناه
STAFF_TRANSITIONS = {
    "processing": [ROLE_INVENTORY, ROLE_SUPPORT, ROLE_ADMIN],
    "shipped": [ROLE_INVENTORY, ROLE_ADMIN],
    "delivered": [ROLE_INVENTORY, ROLE_SUPPORT, ROLE_ADMIN],
    "completed": [ROLE_SUPPORT, ROLE_ADMIN],
    "cancelled": [ROLE_SUPPORT, ROLE_ADMIN],
    "returned": [ROLE_SUPPORT, ROLE_ADMIN],
}


class OrderCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        idempotency_key = request.headers.get("Idempotency-Key", "")
        if not idempotency_key:
            return Response(
                {"detail": "مفتاح عدم التكرار Idempotency-Key مطلوب", "code": "missing_idempotency_key"}, status=400
            )
        address = get_object_or_404(Address, pk=serializer.validated_data["address_id"], user=request.user)
        cart = get_or_create_cart(user=request.user)
        order = create_order_from_cart(
            user=request.user,
            cart=cart,
            shipping_address=address,
            idempotency_key=idempotency_key,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(OrderSerializer(user_orders(request.user), many=True).data)


class OrderDetailView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        # مالك الطلب فقط — غيره يرى 404 لا تسريبًا (SEC-APP-09)
        order = get_object_or_404(Order, pk=pk, user=request.user)
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        order = transition_order(
            order=order, to_status=Order.STATUS_CANCELLED, actor=request.user, reason="إلغاء من العميل"
        )
        return Response(OrderSerializer(order).data)


class OrderTransitionView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_SUPPORT, ROLE_INVENTORY, ROLE_ADMIN]

    def post(self, request, pk):
        serializer = TransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        to_status = serializer.validated_data["to_status"]
        allowed_roles = STAFF_TRANSITIONS.get(to_status, [])
        from apps.core.permissions import user_has_role

        if not any(user_has_role(request.user, r) for r in allowed_roles):
            return Response({"detail": "ليس لديك صلاحية هذا الانتقال", "code": "forbidden_transition"}, status=403)
        order = get_object_or_404(Order, pk=pk)
        order = transition_order(
            order=order, to_status=to_status, actor=request.user, reason=serializer.validated_data.get("reason", "")
        )
        return Response(OrderSerializer(order).data)


class OrderHistoryView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        return Response(OrderHistorySerializer(order.status_history.all(), many=True).data)
