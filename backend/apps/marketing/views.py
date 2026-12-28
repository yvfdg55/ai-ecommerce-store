"""عروض التسويق: تحقق كوبون للمسجل، وإدارة كوبونات/حملات للتسويق."""

from __future__ import annotations

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_MARKETING, HasRole
from apps.core.services import audit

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


class CampaignDetailView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_MARKETING]

    def _campaign(self, pk):
        from django.shortcuts import get_object_or_404

        return get_object_or_404(Campaign, pk=pk)

    def patch(self, request, pk):
        campaign = self._campaign(pk)
        serializer = CampaignSerializer(campaign, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(actor_type="user", actor_id=str(request.user.id), action="campaign.updated", entity_type="campaign", entity_id=str(campaign.id))
        return Response(serializer.data)

    put = patch

    def delete(self, request, pk):
        campaign = self._campaign(pk)
        campaign_id = campaign.id
        campaign.delete()
        audit(actor_type="user", actor_id=str(request.user.id), action="campaign.deleted", entity_type="campaign", entity_id=str(campaign_id))
        return Response(status=status.HTTP_204_NO_CONTENT)
