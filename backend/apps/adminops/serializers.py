"""مسلسلات عمليات الإدارة."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "actor_type", "actor_id", "action", "entity_type", "entity_id", "metadata", "created_at"]
        read_only_fields = fields
