from django.urls import path

from .views import MarkReadView, MyNotificationsView, TemplatesView

urlpatterns = [
    path("mine/", MyNotificationsView.as_view(), name="notifications-mine"),
    path("<int:notification_id>/read/", MarkReadView.as_view(), name="notifications-read"),
    path("templates/", TemplatesView.as_view(), name="notifications-templates"),
]
