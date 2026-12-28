from django.urls import path

from .views import AuditLogListView, DetailedHealthView, OutboxPendingView

urlpatterns = [
    path("health/detailed/", DetailedHealthView.as_view(), name="adminops-health"),
    path("audit-logs/", AuditLogListView.as_view(), name="adminops-audit-logs"),
    path("outbox/pending/", OutboxPendingView.as_view(), name="adminops-outbox-pending"),
]
