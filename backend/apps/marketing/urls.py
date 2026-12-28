from django.urls import path

from .views import CampaignListCreateView, CouponListCreateView, ValidateCouponView

urlpatterns = [
    path("coupons/validate/", ValidateCouponView.as_view(), name="marketing-coupon-validate"),
    path("coupons/", CouponListCreateView.as_view(), name="marketing-coupons"),
    path("campaigns/", CampaignListCreateView.as_view(), name="marketing-campaigns"),
]
