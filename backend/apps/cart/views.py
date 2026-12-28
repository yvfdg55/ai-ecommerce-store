"""عروض السلة: للمستخدم المسجل، وللزائر بسلة جلسة موقعة بالكوكي فقط."""

from __future__ import annotations

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Cart
from .serializers import AddItemSerializer, CartItemSerializer, CartSerializer, SetQuantitySerializer
from .services import add_item, get_or_create_cart, set_quantity

SESSION_CART_KEY = "cart_session_key"


class _CartMixin:
    def _cart(self, request) -> Cart:
        if request.user.is_authenticated:
            return get_or_create_cart(user=request.user)
        key = request.session.get(SESSION_CART_KEY, "")
        return get_or_create_cart(session_key=key)

    def _ensure_guest_session(self, request):
        if not request.user.is_authenticated and SESSION_CART_KEY not in request.session:
            import secrets

            request.session[SESSION_CART_KEY] = secrets.token_urlsafe(24)
            request.session.modified = True


class CartView(_CartMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def get(self, request):
        self._ensure_guest_session(request)
        return Response(CartSerializer(self._cart(request)).data)


class CartAddItemView(_CartMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def post(self, request):
        self._ensure_guest_session(request)
        serializer = AddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = add_item(cart=self._cart(request), **serializer.validated_data)
        return Response(CartItemSerializer(item).data, status=status.HTTP_201_CREATED)


class CartSetQuantityView(_CartMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def post(self, request, variant_id):
        serializer = SetQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = set_quantity(
            cart=self._cart(request), variant_id=variant_id, quantity=serializer.validated_data["quantity"]
        )
        if item is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(CartItemSerializer(item).data)
