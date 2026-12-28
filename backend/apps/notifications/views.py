"""عروض الإشعارات: صندوق المستخدم فقط، وقوالب للمدير."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ROLE_ADMIN, HasRole

from .models import Notification, NotificationTemplate
from .serializers import NotificationSerializer, TemplateSerializer
from .services import mark_read


class MyNotificationsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = request.user.notifications.all()[:100]
        return Response(NotificationSerializer(qs, many=True).data)


class MarkReadView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        notification = get_object_or_404(Notification, pk=notification_id, user=request.user)
        notification = mark_read(notification=notification, user=request.user)
        return Response(NotificationSerializer(notification).data)


class TemplatesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def get(self, request):
        return Response(TemplateSerializer(NotificationTemplate.objects.all(), many=True).data)
