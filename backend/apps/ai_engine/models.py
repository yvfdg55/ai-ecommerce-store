"""نماذج محرك الذكاء الاصطناعي: سجل قرارات، مفتاح إيقاف، ومسودات مستوى 1.

مبدأ حاكم (SEC-AI-02/03/09): هذه الجداول تسجل الاقتراحات والقرارات فقط.
لا تكتب أي وحدة ذكاء في جداول الأسعار أو الطلبات أو المخزون أبدًا.
"""

from __future__ import annotations

from django.db import models

from apps.core.models import TimeStampedModel


class AIDecisionLog(TimeStampedModel):
    """سجل قرار ذكاء واحد (SEC-AI-07): مدخلات منقّاة، مخرجات، مستوى خطورة،
    قرار بشري إن وجد، وأثر — دون أي بيانات سرية أو PII خام."""

    TASK_RECOMMENDATION = "recommendation"
    TASK_SEARCH = "semantic_search"
    TASK_ASSISTANT = "assistant"
    TASK_SENTIMENT = "sentiment"
    TASK_FORECAST_SALES = "forecast_sales"
    TASK_FORECAST_INVENTORY = "forecast_inventory"
    TASK_RFM = "customer_rfm"
    TASK_FRAUD_SIGNAL = "fraud_signal"
    TASK_TYPES = [
        (TASK_RECOMMENDATION, "توصيات"),
        (TASK_SEARCH, "بحث ذكي"),
        (TASK_ASSISTANT, "مساعد تسوق"),
        (TASK_SENTIMENT, "مشاعر"),
        (TASK_FORECAST_SALES, "تنبؤ مبيعات"),
        (TASK_FORECAST_INVENTORY, "تنبؤ مخزون"),
        (TASK_RFM, "شرائح عملاء RFM"),
        (TASK_FRAUD_SIGNAL, "إشارة احتيال"),
    ]

    LEVEL_0 = 0  # قراءة — مسموح تلقائيًا ضمن حدود المعدل والبيانات المنقّاة
    LEVEL_1 = 1  # مسودة — لا تُنشر قبل مراجعة بشرية
    LEVEL_2 = 2  # إجراء قابل للعكس — موافقة بشرية صريحة قبل التنفيذ
    LEVEL_3 = 3  # ممنوع تلقائيًا — دفع/استرداد/سعر/مخزون/حذف (محظور بقيد قاعدة بيانات)

    STATUS_SUGGESTED = "suggested"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_EXECUTED = "executed"
    STATUS_FAILED = "failed"
    STATUS_FALLBACK = "fallback"
    STATUS_CHOICES = [
        (STATUS_SUGGESTED, "مقترح"),
        (STATUS_APPROVED, "معتمد بشريًا"),
        (STATUS_REJECTED, "مرفوض"),
        (STATUS_EXECUTED, "نُفّذ عبر خدمة أعمال"),
        (STATUS_FAILED, "فشل"),
        (STATUS_FALLBACK, "سقط للبديل القواعدي"),
    ]

    task_type = models.CharField(max_length=32, choices=TASK_TYPES, db_index=True)
    risk_level = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_SUGGESTED, db_index=True)
    provider = models.CharField(max_length=32, blank=True)
    model_name = models.CharField(max_length=64, blank=True)
    # مدخلات منقّاة فقط (معرفات وعدّادات) — لا نصوص عملاء خام ولا أسرار
    input_summary = models.JSONField(default=dict)
    output_summary = models.JSONField(default=dict)
    human_decision_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_decisions_reviewed",
        help_text="من اعتمد/رفض بشريًا — مطلوب لمستويي 1 و2",
    )
    human_note = models.CharField(max_length=255, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    failure_reason = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["task_type", "status", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(risk_level__gte=0) & models.Q(risk_level__lte=2),
                name="ai_decision_level_not_3",
            )
        ]

    def __str__(self) -> str:
        return f"ai:{self.task_type} L{self.risk_level} ({self.status})"


class AIDraft(TimeStampedModel):
    """مسودة مستوى 1 (وصف منتج/رد دعم) — لا تُنشر أبدًا دون اعتماد بشري."""

    DRAFT_PRODUCT_DESCRIPTION = "product_description"
    DRAFT_SUPPORT_REPLY = "support_reply"
    DRAFT_TYPES = [
        (DRAFT_PRODUCT_DESCRIPTION, "وصف منتج"),
        (DRAFT_SUPPORT_REPLY, "رد دعم"),
    ]

    draft_type = models.CharField(max_length=32, choices=DRAFT_TYPES, db_index=True)
    content = models.TextField()
    source_summary = models.CharField(max_length=255, blank=True)
    created_by_ai = models.BooleanField(default=True)
    reviewed_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_drafts_reviewed"
    )
    is_approved = models.BooleanField(default=False)
    decision = models.ForeignKey(AIDecisionLog, on_delete=models.SET_NULL, null=True, blank=True, related_name="drafts")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"draft:{self.draft_type} ({'approved' if self.is_approved else 'pending'})"


class AIKillSwitch(TimeStampedModel):
    """مفتاح إيقاف فوري لكل مهمة ذكاء (SEC-AI-08).

    عند تفعيله تتوقف المهمة فورًا وتسقط للبديل القواعدي الحتمي.
    صف واحد لكل مهمة — التفعيل/التعطيل بصلاحية مدير نظام فقط.
    """

    task_type = models.CharField(max_length=32, choices=AIDecisionLog.TASK_TYPES, unique=True)
    is_enabled = models.BooleanField(default=False)  # True = الذكاء موقوف لهذه المهمة
    reason = models.CharField(max_length=255, blank=True)
    updated_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_kill_switches_updated"
    )

    def __str__(self) -> str:
        return f"kill:{self.task_type}={'ON' if self.is_enabled else 'OFF'}"
