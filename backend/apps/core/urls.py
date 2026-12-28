from django.urls import path

from .views import CoreHealthView

urlpatterns = [
    path("health/", CoreHealthView.as_view(), name="core-health"),
]
