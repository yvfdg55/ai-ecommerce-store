"""عروض عمليات الإدارة: صحة تفصيلية وسجل تدقيق للمدير/المالي.

لا تعديل على سجل التدقيق من أي مسار — قراءة مجمّعة فقط (Append-Only).
"""

from __future__ import annotations

from django.db import connection
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import AuditLog, OutboxEvent
from apps.core.permissions import ROLE_ADMIN, ROLE_FINANCE, HasRole

from .serializers import AuditLogSerializer


class DetailedHealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        checks = {"database": False, "outbox_pending": 0}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = True
        except Exception:  # noqa: BLE001 — الفحص نفسه لا يجب أن يسقط
            checks["database"] = False
        try:
            checks["outbox_pending"] = OutboxEvent.objects.filter(published_at__isnull=True).count()
        except Exception:  # noqa: BLE001
            checks["outbox_pending"] = -1
        ready = checks["database"]
        return Response(
            {"status": "ready" if ready else "not_ready", "checks": checks},
            status=200 if ready else 503,
        )


class AuditLogListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN, ROLE_FINANCE]

    def get(self, request):
        qs = AuditLog.objects.all()
        action = request.query_params.get("action", "")
        if action:
            qs = qs.filter(action=action)
        return Response(AuditLogSerializer(qs[:200], many=True).data)


class OutboxPendingView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def get(self, request):
        qs = OutboxEvent.objects.filter(published_at__isnull=True).order_by("created_at")[:100]
        return Response(
            [
                {
                    "id": str(e.id),
                    "event_type": e.event_type,
                    "aggregate": f"{e.aggregate_type}:{e.aggregate_id}",
                    "attempts": e.attempts,
                    "created_at": e.created_at.isoformat(),
                }
                for e in qs
            ]
        )
