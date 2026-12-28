"""مسارات جذرية — كل API تحت /api/v1/ (Versioned APIs)."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

# ملفات urls فارغة مؤقتًا للتطبيقات غير المنفذة بعد — تُستبدل في مرحلة كل تطبيق.
# وجودها يمنع فشل الاستيراد، وعدم وجود مسارات فيها يمنع أي وصول غير مقصود.
_EMPTY = []


def health(request):  # فحص حيوية بسيط؛ الجاهزية التفصيلية في adminops
    return JsonResponse({"status": "ok", "service": "ai-ecommerce-platform"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/accounts/", include("apps.accounts.urls")),
    path("api/v1/catalog/", include("apps.catalog.urls")),
    path("api/v1/inventory/", include("apps.inventory.urls")),
    path("api/v1/cart/", include("apps.cart.urls")),
    path("api/v1/orders/", include("apps.orders.urls")),
    path("api/v1/payments/", include("apps.payments.urls")),
    path("api/v1/shipping/", include("apps.shipping.urls")),
    path("api/v1/reviews/", include("apps.reviews.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/marketing/", include("apps.marketing.urls")),
    path("api/v1/analytics/", include("apps.analytics.urls")),
    path("api/v1/adminops/", include("apps.adminops.urls")),
    path("api/v1/ai/", include("apps.ai_engine.urls")),
]
