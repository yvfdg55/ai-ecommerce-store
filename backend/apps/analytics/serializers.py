"""مسلسلات التحليلات — أنواع أحداث مغلقة وبيانات منقّاة."""

from __future__ import annotations

from rest_framework import serializers

from .models import UserEvent


class EventCreateSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(choices=UserEvent.EVENT_TYPES)
    session_key = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    product_id = serializers.IntegerField(required=False, allow_null=True)
    variant_id = serializers.IntegerField(required=False, allow_null=True)
    search_query = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    metadata = serializers.DictField(required=False, default=dict)
