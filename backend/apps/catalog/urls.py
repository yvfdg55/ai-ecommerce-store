from django.urls import path

from .views import (
    CategoryListCreateView,
    ProductCreateView,
    ProductDetailView,
    ProductListView,
    ProductManagementListView,
    VariantCreateView,
)

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="catalog-categories"),
    path("products/", ProductListView.as_view(), name="catalog-products"),
    path("products/manage/", ProductManagementListView.as_view(), name="catalog-product-management"),
    path("products/create/", ProductCreateView.as_view(), name="catalog-product-create"),
    path("products/<int:pk>/", ProductDetailView.as_view(), name="catalog-product-detail"),
    path("products/<int:product_id>/variants/", VariantCreateView.as_view(), name="catalog-variant-create"),
]
