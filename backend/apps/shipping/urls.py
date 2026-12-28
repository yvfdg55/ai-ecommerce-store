from django.urls import path

from .views import ApplyShippingView, DispatchShipmentView, MyShipmentView, ShippingQuoteView

urlpatterns = [
    path("quote/", ShippingQuoteView.as_view(), name="shipping-quote"),
    path("orders/<uuid:order_id>/apply/", ApplyShippingView.as_view(), name="shipping-apply"),
    path("orders/<uuid:order_id>/mine/", MyShipmentView.as_view(), name="shipping-mine"),
    path("shipments/<int:shipment_id>/dispatch/", DispatchShipmentView.as_view(), name="shipping-dispatch"),
]
