from django.urls import path

from .views import RecordEventView, SalesSummaryView, TopProductsView

urlpatterns = [
    path("events/", RecordEventView.as_view(), name="analytics-events"),
    path("reports/sales-summary/", SalesSummaryView.as_view(), name="analytics-sales-summary"),
    path("reports/top-products/", TopProductsView.as_view(), name="analytics-top-products"),
]
