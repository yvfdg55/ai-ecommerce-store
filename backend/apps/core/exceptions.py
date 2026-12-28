"""معالجة أخطاء موحدة: رسائل آمنة للعميل وتفاصيل داخلية في السجلات فقط."""

from __future__ import annotations

import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class BusinessError(Exception):
    """خطأ أعمال متوقع برسالة آمنة للعميل."""

    def __init__(self, message: str, code: str = "business_error", status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


class InsufficientStock(BusinessError):
    def __init__(self, message: str = "الكمية المطلوبة غير متاحة") -> None:
        super().__init__(message, code="insufficient_stock", status=409)


class InvalidStateTransition(BusinessError):
    def __init__(self, message: str = "انتقال حالة غير مسموح") -> None:
        super().__init__(message, code="invalid_transition", status=409)


def api_exception_handler(exc, context):  # noqa: ANN001 - توقيع DRF
    """يحول الاستثناءات المعروفة لردود آمنة دون تسريب Stack Traces."""
    if isinstance(exc, BusinessError):
        return Response({"detail": exc.message, "code": exc.code}, status=exc.status)
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response({"detail": "حدث خطأ داخلي", "code": "internal_error"}, status=500)
    return response
