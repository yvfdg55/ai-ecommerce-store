"""مسلسلات التقييمات."""

from __future__ import annotations

from rest_framework import serializers

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    # اسم عرض فقط — لا بريد عميل في الاستجابات العامة (منع تسريب PII)
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            "id",
            "product",
            "author_name",
            "rating",
            "title",
            "body",
            "is_verified_purchase",
            "status",
            "created_at",
        ]
        read_only_fields = fields

    def get_author_name(self, obj) -> str:
        name = (getattr(obj.user, "full_name", "") or "").strip()
        return name or "عميل موثّق"


class CreateReviewSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    body = serializers.CharField(required=False, allow_blank=True, default="")


class ModerateSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
