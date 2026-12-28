"""عروض النواة: فحوص صحة منفصلة الحيوية عن الجاهزية."""

from __future__ import annotations

from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class CoreHealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):  # noqa: ANN001
        checks = {"database": False}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = True
        except Exception:
            checks["database"] = False
        ready = checks["database"]
        return Response(
            {"status": "ready" if ready else "not_ready", "checks": checks},
            status=200 if ready else 503,
        )
