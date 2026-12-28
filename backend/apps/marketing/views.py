"""عروض التسويق: تحقق كوبون للمسجل، وإدارة كوبونات/حملات للتسويق."""

from __future__ import annotations

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_MARKETING, HasRole

from .models import Campaign, Coupon
from .serializers import CampaignSerializer, CouponSerializer, ValidateCouponSerializer
from .services import compute_discount, validate_coupon


class ValidateCouponView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ValidateCouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = validate_coupon(user=request.user, **serializer.validated_data)
        discount = compute_discount(coupon, serializer.validated_data["subtotal"])
        return Response({"code": coupon.code, "discount": str(discount), "discount_type": coupon.discount_type})


class CouponListCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_MARKETING]

    def get(self, request):
        return Response(CouponSerializer(Coupon.objects.all(), many=True).data)

    def post(self, request):
        serializer = CouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CampaignListCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_MARKETING]

    def get(self, request):
        return Response(CampaignSerializer(Campaign.objects.all(), many=True).data)

    def post(self, request):
        serializer = CampaignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(created_by=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
