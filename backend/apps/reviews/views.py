"""عروض التقييمات: منشورة للعامة، إنشاء للمشتري الموثق، إشراف للدعم."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_SUPPORT, HasRole

from .models import Review
from .serializers import CreateReviewSerializer, ModerateSerializer, ReviewSerializer
from .services import create_review, moderate_review, product_rating_summary


class ProductReviewsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, product_id):
        qs = Review.objects.filter(product_id=product_id, status=Review.STATUS_APPROVED).select_related("user")
        summary = product_rating_summary(product_id)
        return Response(
            {
                "average": str(summary["average"]) if summary["average"] is not None else None,
                "count": summary["count"],
                "results": ReviewSerializer(qs, many=True).data,
            }
        )


class CreateReviewView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        serializer = CreateReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = create_review(user=request.user, product_id=product_id, **serializer.validated_data)
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class ModerateReviewView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_SUPPORT]

    def post(self, request, review_id):
        serializer = ModerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = get_object_or_404(Review, pk=review_id)
        review = moderate_review(review=review, actor=request.user, **serializer.validated_data)
        return Response(ReviewSerializer(review).data)
