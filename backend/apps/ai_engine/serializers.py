"""مسلسلات محرك الذكاء — مدخلات محدودة الطول ومُتحقق منها خادميًا."""

from __future__ import annotations

from rest_framework import serializers

from .models import AIDecisionLog, AIDraft, AIKillSwitch


class RecommendationQuerySerializer(serializers.Serializer):
    product_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    limit = serializers.IntegerField(required=False, default=8, min_value=1, max_value=24)


class SearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(max_length=200)
    limit = serializers.IntegerField(required=False, default=12, min_value=1, max_value=24)


class AssistantQuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)


class DraftCreateSerializer(serializers.Serializer):
    draft_type = serializers.ChoiceField(choices=AIDraft.DRAFT_TYPES)
    content = serializers.CharField(max_length=10000)
    source_summary = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class DraftReviewSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class DecisionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIDecisionLog
        fields = [
            "id",
            "task_type",
            "risk_level",
            "status",
            "provider",
            "model_name",
            "input_summary",
            "output_summary",
            "human_decision_by",
            "human_note",
            "latency_ms",
            "failure_reason",
            "created_at",
        ]
        read_only_fields = fields


class DraftSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIDraft
        fields = [
            "id",
            "draft_type",
            "content",
            "source_summary",
            "is_approved",
            "reviewed_by",
            "decision",
            "created_at",
        ]
        read_only_fields = fields


class KillSwitchSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIKillSwitch
        fields = ["task_type", "is_enabled", "reason", "updated_by", "updated_at"]
        read_only_fields = ["updated_by", "updated_at"]


class KillSwitchUpdateSerializer(serializers.Serializer):
    task_type = serializers.ChoiceField(choices=AIDecisionLog.TASK_TYPES)
    is_enabled = serializers.BooleanField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
