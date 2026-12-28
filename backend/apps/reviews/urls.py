from django.urls import path

from .views import CreateReviewView, ModerateReviewView, ProductReviewsView

urlpatterns = [
    path("products/<int:product_id>/", ProductReviewsView.as_view(), name="reviews-list"),
    path("products/<int:product_id>/create/", CreateReviewView.as_view(), name="reviews-create"),
    path("<int:review_id>/moderate/", ModerateReviewView.as_view(), name="reviews-moderate"),
]
