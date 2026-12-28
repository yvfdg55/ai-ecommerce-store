from django.urls import path

from .views import InitiatePaymentView, MyPaymentsView, RefundDecisionView, RefundRequestView, WebhookView

urlpatterns = [
    path("orders/<uuid:order_id>/initiate/", InitiatePaymentView.as_view(), name="payments-initiate"),
    path("mine/", MyPaymentsView.as_view(), name="payments-mine"),
    path("webhooks/<str:provider>/", WebhookView.as_view(), name="payments-webhook"),
    path("<uuid:payment_id>/refund-requests/", RefundRequestView.as_view(), name="payments-refund-request"),
    path("refunds/<uuid:refund_id>/decision/", RefundDecisionView.as_view(), name="payments-refund-decision"),
]
