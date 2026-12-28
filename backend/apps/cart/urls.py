from django.urls import path

from .views import CartAddItemView, CartSetQuantityView, CartView

urlpatterns = [
    path("", CartView.as_view(), name="cart-detail"),
    path("items/", CartAddItemView.as_view(), name="cart-add"),
    path("items/<int:variant_id>/quantity/", CartSetQuantityView.as_view(), name="cart-set-quantity"),
]
