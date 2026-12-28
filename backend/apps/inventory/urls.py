from django.urls import path

from .views import StockAdjustView, StockLevelListView, StockMovementListView, VariantStockView

urlpatterns = [
    path("levels/", StockLevelListView.as_view(), name="inventory-levels"),
    path("adjust/", StockAdjustView.as_view(), name="inventory-adjust"),
    path("movements/", StockMovementListView.as_view(), name="inventory-movements"),
    path("variants/<int:variant_id>/stock/", VariantStockView.as_view(), name="inventory-variant-stock"),
]
