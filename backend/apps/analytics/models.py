"""نماذج التحليلات: أحداث سلوك مجهولة الهوية قابلة للتنقية."""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class UserEvent(TimeStampedModel):
    """حدث سلوك — بلا محتوى حر من العميل، وبلا بيانات سرية أبدًا."""

    EVENT_TYPES = [
        ("product_view", "مشاهدة منتج"),
        ("product_click", "نقر منتج"),
        ("search", "بحث"),
        ("add_to_cart", "إضافة للسلة"),
        ("purchase", "شراء"),
        ("page_view", "مشاهدة صفحة"),
    ]

    event_type = models.CharField(max_length=32, choices=EVENT_TYPES, db_index=True)
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )
    search_query_hash = models.CharField(max_length=64, blank=True)  # بصمة لا النص الخام
    metadata = models.JSONField(default=dict)  # منقّاة عند الإنشاء

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["event_type", "created_at"])]

    def __str__(self) -> str:
        return f"{self.event_type} @{self.created_at:%Y-%m-%d}"
