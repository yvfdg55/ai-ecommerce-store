"""عروض التحليلات: تسجيل حدث منقّى، وتقارير مجمّعة للمدير المالي/النظام."""

from __future__ import annotations

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_ADMIN, ROLE_FINANCE, HasRole

from .serializers import EventCreateSerializer
from .services import record_event, sales_summary, top_products


class RecordEventView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def post(self, request):
        serializer = EventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        event = record_event(user=user, **serializer.validated_data)
        return Response({"id": event.id, "event_type": event.event_type}, status=status.HTTP_201_CREATED)


class SalesSummaryView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE, ROLE_ADMIN]

    def get(self, request):
        try:
            days = min(max(int(request.query_params.get("days", "30")), 1), 365)
        except (TypeError, ValueError):
            days = 30
        summary = sales_summary(days=days)
        return Response(
            {
                "days": summary["days"],
                "revenue": str(summary["revenue"]) if summary["revenue"] is not None else "0",
                "orders": summary["orders"],
                "by_status": summary["by_status"],
            }
        )


class TopProductsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE, ROLE_ADMIN]

    def get(self, request):
        rows = top_products(limit=10)
        return Response(
            [
                {
                    "product_id": r["variant__product_id"],
                    "name": r["product_name_snapshot"],
                    "units": r["units"],
                    "revenue": str(r["revenue"]),
                }
                for r in rows
            ]
        )
