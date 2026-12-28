from django.urls import path

from .views import (
    OrderCancelView,
    OrderCreateView,
    OrderDetailView,
    OrderHistoryView,
    OrderListView,
    OrderTransitionView,
)

urlpatterns = [
    path("", OrderCreateView.as_view(), name="orders-create"),
    path("mine/", OrderListView.as_view(), name="orders-mine"),
    path("<uuid:pk>/", OrderDetailView.as_view(), name="orders-detail"),
    path("<uuid:pk>/cancel/", OrderCancelView.as_view(), name="orders-cancel"),
    path("<uuid:pk>/transition/", OrderTransitionView.as_view(), name="orders-transition"),
    path("<uuid:pk>/history/", OrderHistoryView.as_view(), name="orders-history"),
]
