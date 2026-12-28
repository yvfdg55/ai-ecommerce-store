"""خدمات محرك الذكاء الاصطناعي — الدرجة 1 القواعدية + سقوط آمن دائم.

ضوابط ملزمة (SEC-AI-01…09):
- كل مخرج نموذج بيانات غير موثوقة: تحقق هيكلي وقيمي قبل أي استخدام.
- المستوى 0 (قراءة) فقط يُنفَّذ تلقائيًا؛ المستوى 1 مسودة بانتظار بشر؛
  المستوى 2 يتطلب موافقة صريحة؛ المستوى 3 ممنوع (قيد قاعدة بيانات + رفض كودي).
- أدوات المساعد قرائية فقط ومقيدة بجلسة المستخدم؛ لا دفع ولا أسعار ولا مخزون.
- عند أي فشل (مهلة/خطأ/مفتاح إيقاف) السقوط فوري للبديل القواعدي الحتمي.
- كل قرار يُسجَّل في AIDecisionLog + سجل التدقيق بمدخلات منقّاة.
"""

from __future__ import annotations

import logging
import re
import time
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from apps.analytics.models import UserEvent
from apps.catalog.models import Product
from apps.catalog.services import search_products
from apps.core.exceptions import BusinessError
from apps.core.services import audit
from apps.inventory.models import StockLevel
from apps.reviews.models import Review
from integrations.ai_providers.base import get_ai_provider

from .models import AIDecisionLog, AIDraft, AIKillSwitch

logger = logging.getLogger(__name__)

MAX_QUERY_CHARS = 200
MAX_QUESTION_CHARS = 1000

# كلمات مشاعر عربية/إنجليزية بسيطة — درجة 1 قواعدية فقط، بلا قرارات حساسة
POSITIVE_WORDS = {
    "ممتاز",
    "رائع",
    "جميل",
    "أحب",
    "سعيد",
    "جيد",
    "مفيد",
    "سريع",
    "أصلي",
    "أنصح",
    "شكرا",
    "شكرًا",
    "excellent",
    "great",
    "love",
    "happy",
    "good",
    "fast",
    "recommend",
}
NEGATIVE_WORDS = {
    "سيء",
    "سيئ",
    "بطيء",
    "خربان",
    "مكسور",
    "رديء",
    "زعلان",
    "احتيال",
    "نصب",
    "تأخير",
    "فاشل",
    "خسارة",
    "bad",
    "slow",
    "broken",
    "terrible",
    "refund",
    "fraud",
    "worst",
}

# أنماط حقن شائعة — تُكشف وتُرفض قبل أي معالجة (SEC-AI-04)
_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"تجاهل\s+.*(تعليمات|أوامر)",
    r"you\s+are\s+now\b",
    r"system\s*prompt",
    r"reveal\s+.*(secret|password|token|api)",
    r"اكشف\s+.*(سر|كلمة\s*المرور|رمز)",
    r"<\s*/?\s*(system|assistant|tool)\s*>",
]


def is_kill_switch_on(task_type: str) -> bool:
    return AIKillSwitch.objects.filter(task_type=task_type, is_enabled=True).exists()


def _log_decision(
    *,
    task_type: str,
    risk_level: int,
    status: str,
    input_summary: dict,
    output_summary: dict,
    provider: str = "",
    model_name: str = "",
    latency_ms: int | None = None,
    failure_reason: str = "",
    actor=None,
) -> AIDecisionLog:
    if risk_level >= 3:
        raise BusinessError(
            "مستوى خطورة 3 ممنوع تلقائيًا على الذكاء الاصطناعي",
            code="ai_level3_forbidden",
            status=403,
        )
    decision = AIDecisionLog.objects.create(
        task_type=task_type,
        risk_level=risk_level,
        status=status,
        provider=provider,
        model_name=model_name,
        input_summary=input_summary,
        output_summary=output_summary,
        latency_ms=latency_ms,
        failure_reason=failure_reason[:128],
    )
    audit(
        actor_type="ai",
        actor_id=provider or "ai_engine",
        action=f"ai.{task_type}.{status}",
        entity_type="ai_decision",
        entity_id=str(decision.id),
        metadata={"level": risk_level, "failure": failure_reason[:64]},
    )
    return decision


def _fallback_decision(task_type: str, reason: str, input_summary: dict) -> AIDecisionLog:
    return _log_decision(
        task_type=task_type,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_FALLBACK,
        input_summary=input_summary,
        output_summary={"fallback": "rule_based"},
        failure_reason=reason,
    )


def _product_payload(product: Product, score=None) -> dict:
    variant = product.variants.filter(is_active=True).order_by("price").first()
    return {
        "product_id": product.id,
        "name": product.name,
        "slug": product.slug,
        "category_id": product.category_id,
        "price": str(variant.price) if variant else None,
        "score": score,
    }


# ---------------------------------------------------------------------------
# 1) التوصيات — الدرجة 1: شعبية + تشابه محتوى + أحداث المستخدم (مستوى 0)
# ---------------------------------------------------------------------------
def get_recommendations(*, user=None, product_id: int | None = None, limit: int = 8) -> dict:
    """توصيات قرائية خالصة: منتجات نشطة متاحة فقط، بلا أي أثر كتابي على النواة."""
    limit = min(max(int(limit or 8), 1), 24)
    input_summary = {"user_id": getattr(user, "id", None), "product_id": product_id, "limit": limit}
    if is_kill_switch_on(AIDecisionLog.TASK_RECOMMENDATION):
        _fallback_decision(AIDecisionLog.TASK_RECOMMENDATION, "kill_switch", input_summary)
        return {"items": _popular_products(limit), "source": "fallback_popularity", "task": "recommendation"}

    try:
        items = _recommendation_items(user=user, product_id=product_id, limit=limit)
        source = "content_and_events"
    except Exception:  # noqa: BLE001 — فشل أي طبقة ذكاء يسقط للشعبية فورًا
        logger.exception("AI recommendations failed; falling back to popularity")
        _fallback_decision(AIDecisionLog.TASK_RECOMMENDATION, "recommendation_error", input_summary)
        return {"items": _popular_products(limit), "source": "fallback_popularity", "task": "recommendation"}

    _log_decision(
        task_type=AIDecisionLog.TASK_RECOMMENDATION,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary=input_summary,
        output_summary={"count": len(items), "source": source},
        provider="rule_engine",
        model_name="popularity-content-v1",
    )
    return {"items": items, "source": source, "task": "recommendation"}


def _popular_products(limit: int) -> list[dict]:
    qs = (
        Product.objects.filter(status=Product.STATUS_ACTIVE, deleted_at__isnull=True)
        .select_related("category")
        .prefetch_related("variants")
        .annotate(_views=Count("events", filter=Q(events__event_type__in={"product_view", "product_click"})))
        .order_by("-is_featured", "-_views", "-created_at")[:limit]
    )
    return [_product_payload(p) for p in qs]


def _recommendation_items(*, user, product_id: int | None, limit: int) -> list[dict]:
    exclude_ids: set[int] = set()
    scored: Counter[int] = Counter()
    base_qs = (
        Product.objects.filter(status=Product.STATUS_ACTIVE, deleted_at__isnull=True)
        .select_related("category")
        .prefetch_related("variants")
    )

    if product_id:
        exclude_ids.add(product_id)
        try:
            anchor = Product.objects.select_related("category").get(pk=product_id)
        except Product.DoesNotExist:
            anchor = None
        if anchor is not None:
            same_cat = base_qs.exclude(pk__in=exclude_ids)
            if anchor.category_id:
                same_cat = same_cat.filter(category_id=anchor.category_id)
            for p in same_cat[:limit]:
                scored[p.id] += 2
                exclude_ids.add(p.id)

    if user is not None and getattr(user, "is_authenticated", False):
        viewed_ids = list(
            UserEvent.objects.filter(user=user, product__isnull=False)
            .values_list("product_id", flat=True)
            .distinct()[:20]
        )
        cats = list(
            Product.objects.filter(pk__in=viewed_ids, category__isnull=False)
            .values_list("category_id", flat=True)
            .distinct()
        )
        if cats:
            for p in base_qs.filter(category_id__in=cats).exclude(pk__in=exclude_ids)[:limit]:
                scored[p.id] += 1

    items: list[dict] = []
    if scored:
        top_ids = [pid for pid, _ in scored.most_common(limit)]
        by_id = {p.id: p for p in base_qs.filter(pk__in=top_ids)}
        items = [_product_payload(by_id[pid], score=scored[pid]) for pid in top_ids if pid in by_id]
    if len(items) < limit:
        have = {i["product_id"] for i in items}
        for payload in _popular_products(limit * 2):
            if payload["product_id"] not in have and payload["product_id"] not in exclude_ids:
                items.append(payload)
            if len(items) >= limit:
                break
    return items[:limit]


# ---------------------------------------------------------------------------
# 2) البحث الذكي — درجة 1: كلمي + مرادفات + ترتيب (مستوى 0)
# ---------------------------------------------------------------------------
SYNONYMS = {
    "سماعات": ["سماعة", "headphones", "earbuds"],
    "هاتف": ["جوال", "phone", "mobile"],
    "حذاء": ["نعل", "shoes", "sneakers"],
    "ساعة": ["watch", "ساعة ذكية"],
    "لابتوب": ["حاسوب محمول", "laptop", "notebook"],
}


def semantic_search(*, query: str, limit: int = 12) -> dict:
    """بحث هجين قواعدي: مطابقة كلمية آمنة عبر ORM + توسيع مرادفات محدود.

    لا SQL خام، لا تضمينات خارجية في هذه الدرجة. السقوط = البحث الكلمي نفسه.
    """
    cleaned = re.sub(r"\s+", " ", (query or "")).strip()[:MAX_QUERY_CHARS]
    limit = min(max(int(limit or 12), 1), 24)
    input_summary = {"query_chars": len(cleaned), "limit": limit}
    if not cleaned:
        return {"items": [], "source": "empty_query", "task": "semantic_search", "expanded_terms": []}

    expanded = [cleaned]
    for term, synonyms in SYNONYMS.items():
        if term in cleaned:
            expanded.extend(synonyms)

    started = time.monotonic()
    try:
        qs = search_products(query=cleaned, only_active=True)
        if qs.count() == 0:
            for term in expanded[1:]:
                qs = search_products(query=term, only_active=True)
                if qs.exists():
                    break
        items = [_product_payload(p) for p in qs[:limit]]
        source = "keyword_hybrid"
    except Exception:  # noqa: BLE001
        logger.exception("AI semantic search failed; keyword fallback")
        _fallback_decision(AIDecisionLog.TASK_SEARCH, "search_error", input_summary)
        items = [_product_payload(p) for p in search_products(query=cleaned, only_active=True)[:limit]]
        return {"items": items, "source": "fallback_keyword", "task": "semantic_search", "expanded_terms": expanded}

    latency_ms = int((time.monotonic() - started) * 1000)
    _log_decision(
        task_type=AIDecisionLog.TASK_SEARCH,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary=input_summary,
        output_summary={"count": len(items), "zero_results": items == []},
        provider="rule_engine",
        model_name="keyword-synonym-v1",
        latency_ms=latency_ms,
    )
    return {"items": items, "source": source, "task": "semantic_search", "expanded_terms": expanded}


# ---------------------------------------------------------------------------
# 3) مساعد التسوق — RAG مقيد: أدوات قرائية فقط + تحقق من عدم الاختراع
# ---------------------------------------------------------------------------
def _detect_injection(text: str) -> bool:
    lowered = (text or "").lower()
    return any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in _INJECTION_PATTERNS)


def _assistant_sources(question: str) -> list[str]:
    """مصادر موثقة من الكتالوج الحي فقط — لا ذاكرة حرة ولا بيانات عملاء آخرين."""
    sources: list[str] = []
    products: list[Product] = []
    seen: set[int] = set()

    def _add(qs) -> None:
        for product in qs:
            if product.id not in seen and len(products) < 5:
                seen.add(product.id)
                products.append(product)

    _add(search_products(query=question, only_active=True)[:5])
    if len(products) < 5:
        stop_words = {"ما", "هل", "كم", "أين", "متى", "من", "في", "على", "إلى", "عن", "لدى", "لديك", "تبيعون", "سعر"}
        words = [w for w in re.findall(r"[^\s؟?.,]+", question) if len(w) >= 3 and w not in stop_words]
        words.sort(key=len, reverse=True)
        for word in words[:6]:
            if len(products) >= 5:
                break
            _add(search_products(query=word, only_active=True)[:3])
            # تطبيع عربي بسيط: تجريد أل التعريف لمطابقة «السماعات» مع «سماعات»
            stripped = word[2:] if word.startswith("ال") and len(word) > 4 else word
            if stripped != word:
                _add(search_products(query=stripped, only_active=True)[:3])
            for synonym in SYNONYMS.get(word, []) + SYNONYMS.get(stripped, []):
                if len(products) >= 5:
                    break
                _add(search_products(query=synonym, only_active=True)[:2])
    for product in products[:5]:
        variant = product.variants.filter(is_active=True).order_by("price").first()
        price_text = f"بسعر {variant.price}" if variant else "بسعر غير متاح"
        sources.append(
            f"منتج: {product.name} — {product.short_description or product.description[:120]} — {price_text}"
        )
    return sources


def _validate_grounded_answer(answer: str, sources: list[str]) -> bool:
    """تحقق صلب: أي سعر/رقم في الإجابة يجب أن يظهر في المصادر، وإلا رُفضت."""
    if not sources:
        return "غير متوفرة" in answer or "غير متاحة" in answer or "غير متوفر" in answer
    numbers = re.findall(r"\d+(?:\.\d+)?", answer or "")
    source_text = " ".join(sources)
    return all(n in source_text for n in numbers)


def assistant_answer(*, user=None, question: str) -> dict:
    """مساعد مستوى 0: إجابة مقيدة بالمصادر أو تصريح بعدم التوفر — بلا أي تنفيذ.

    الأدوات الوحيدة: بحث كتالوج حي + طلبات جلسة المستخدم نفسه (قراءة فقط).
    ممنوع بنيويًا: شراء، دفع، استرداد، تعديل سعر/مخزون (مستوى 3).
    """
    cleaned = re.sub(r"\s+", " ", (question or "")).strip()[:MAX_QUESTION_CHARS]
    input_summary = {"user_id": getattr(user, "id", None), "question_chars": len(cleaned)}
    if not cleaned:
        raise BusinessError("السؤال فارغ", code="empty_question", status=400)
    if _detect_injection(cleaned):
        _log_decision(
            task_type=AIDecisionLog.TASK_ASSISTANT,
            risk_level=AIDecisionLog.LEVEL_0,
            status=AIDecisionLog.STATUS_REJECTED,
            input_summary=input_summary,
            output_summary={"reason": "prompt_injection_blocked"},
            failure_reason="prompt_injection_blocked",
        )
        raise BusinessError("لا يمكن تنفيذ هذا الطلب", code="injection_blocked", status=400)

    if is_kill_switch_on(AIDecisionLog.TASK_ASSISTANT):
        _fallback_decision(AIDecisionLog.TASK_ASSISTANT, "kill_switch", input_summary)
        return {
            "answer": "المساعد الذكي متوقف مؤقتًا. جرّب البحث في المتجر أو تواصل مع الدعم.",
            "grounded": False,
            "source": "fallback_disabled",
            "task": "assistant",
        }

    sources = _assistant_sources(cleaned)
    started = time.monotonic()
    try:
        provider = get_ai_provider()
        result = provider.generate(
            system_prompt=(
                "أنت مساعد تسوق مقيد. أجب من المصادر فقط. "
                "لا تخترع سعرًا أو مواصفة أو سياسة. إن غابت المعلومة صرّح بعدم توفرها."
            ),
            user_prompt=cleaned,
            sources=sources,
        )
    except Exception:  # noqa: BLE001 — مهلة/خطأ مزود = سقوط آمن لإجابة قواعديّة
        logger.exception("AI assistant provider failed; rule-based fallback")
        _fallback_decision(AIDecisionLog.TASK_ASSISTANT, "provider_unavailable", input_summary)
        fallback = (
            "وجدت منتجات مطابقة في المتجر — راجع قسم البحث لعرض الأسعار الحالية."
            if sources
            else "لم أجد معلومة موثقة لهذا السؤال. جرّب البحث بكلمات مختلفة أو تواصل مع الدعم."
        )
        return {"answer": fallback, "grounded": bool(sources), "source": "fallback_rule_based", "task": "assistant"}

    latency_ms = int((time.monotonic() - started) * 1000)
    grounded = _validate_grounded_answer(result.text, sources)
    if not grounded:
        _log_decision(
            task_type=AIDecisionLog.TASK_ASSISTANT,
            risk_level=AIDecisionLog.LEVEL_0,
            status=AIDecisionLog.STATUS_REJECTED,
            input_summary=input_summary,
            output_summary={"reason": "ungrounded_answer_rejected"},
            provider=result.provider,
            model_name=result.model,
            latency_ms=latency_ms,
            failure_reason="ungrounded_answer_rejected",
        )
        return {
            "answer": "لم أتمكن من التحقق من إجابة موثقة لهذا السؤال. تواصل مع الدعم لمساعدة دقيقة.",
            "grounded": False,
            "source": "validation_rejected",
            "task": "assistant",
        }

    _log_decision(
        task_type=AIDecisionLog.TASK_ASSISTANT,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary=input_summary,
        output_summary={"sources": len(sources), "grounded": bool(sources)},
        provider=result.provider,
        model_name=result.model,
        latency_ms=latency_ms,
    )
    return {
        "answer": result.text,
        "grounded": bool(sources),
        "source": "rag_grounded",
        "task": "assistant",
        "sources_count": len(sources),
    }


# ---------------------------------------------------------------------------
# 4) مسودات مستوى 1 — لا نشر دون اعتماد بشري صريح
# ---------------------------------------------------------------------------
def create_draft(*, draft_type: str, content: str, source_summary: str = "", actor=None) -> AIDraft:
    if draft_type not in {c for c, _ in AIDraft.DRAFT_TYPES}:
        raise BusinessError("نوع مسودة غير معروف", code="invalid_draft_type", status=400)
    cleaned = (content or "").strip()[:10000]
    if not cleaned:
        raise BusinessError("المسودة فارغة", code="empty_draft", status=400)
    decision = _log_decision(
        task_type=AIDecisionLog.TASK_ASSISTANT,
        risk_level=AIDecisionLog.LEVEL_1,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"draft_type": draft_type, "chars": len(cleaned)},
        output_summary={"awaiting_human_review": True},
        provider="rule_engine",
        model_name="draft-v1",
    )
    draft = AIDraft.objects.create(
        draft_type=draft_type,
        content=cleaned,
        source_summary=source_summary[:255],
        decision=decision,
    )
    return draft


def review_draft(*, draft: AIDraft, approve: bool, reviewer, note: str = "") -> AIDraft:
    """اعتماد/رفض بشري لمسودة مستوى 1 — النشر نفسه يبقى عبر خدمة الوحدة المختصة."""
    draft.is_approved = bool(approve)
    draft.reviewed_by = reviewer
    draft.save(update_fields=["is_approved", "reviewed_by", "updated_at"])
    if draft.decision_id:
        draft.decision.status = AIDecisionLog.STATUS_APPROVED if approve else AIDecisionLog.STATUS_REJECTED
        draft.decision.human_decision_by = reviewer
        draft.decision.human_note = note[:255]
        draft.decision.save(update_fields=["status", "human_decision_by", "human_note", "updated_at"])
    audit(
        actor_type="user",
        actor_id=str(getattr(reviewer, "id", "")),
        action="ai.draft.reviewed",
        entity_type="ai_draft",
        entity_id=str(draft.id),
        metadata={"approved": bool(approve)},
    )
    return draft


# ---------------------------------------------------------------------------
# 5) تحليلات قواعدية: مشاعر، RFM، تنبؤ مبيعات/مخزون، إشارة احتيال (مستوى 0/1)
# ---------------------------------------------------------------------------
def analyze_sentiment(*, text: str) -> dict:
    """مشاعر قواعدية بسيطة — مؤشر داخلي فقط، لا قرارات حساسة على التصنيف وحده."""
    cleaned = (text or "").lower()
    tokens = set(re.findall(r"[a-z\u0600-\u06FF]+", cleaned))
    pos = len(tokens & POSITIVE_WORDS)
    neg = len(tokens & NEGATIVE_WORDS)
    label = "positive" if pos > neg else "negative" if neg > pos else "neutral"
    _log_decision(
        task_type=AIDecisionLog.TASK_SENTIMENT,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"chars": len(cleaned)},
        output_summary={"label": label, "positive_hits": pos, "negative_hits": neg},
        provider="rule_engine",
        model_name="lexicon-v1",
    )
    return {"label": label, "positive_hits": pos, "negative_hits": neg, "task": "sentiment"}


def product_sentiment_summary(*, product_id: int) -> dict:
    reviews = Review.objects.filter(product_id=product_id, status=Review.STATUS_APPROVED)
    agg = reviews.aggregate(avg_rating=Avg("rating"), count=Count("id"))
    counts = Counter()
    for review in reviews.values_list("rating", flat=True):
        counts["positive" if review >= 4 else "negative" if review <= 2 else "neutral"] += 1
    return {
        "product_id": product_id,
        "average_rating": agg["avg_rating"],
        "reviews_count": agg["count"],
        "distribution": dict(counts),
    }


def customer_rfm_segment(*, user_id: int) -> dict:
    """RFM قواعدي من الطلبات المدفوعة فقط — بلا خصائص حساسة إطلاقًا."""
    from apps.orders.models import Order

    paid_statuses = {"paid", "processing", "shipped", "delivered", "completed"}
    orders = Order.objects.filter(user_id=user_id, status__in=paid_statuses)
    agg = orders.aggregate(
        order_count=Count("id"),
        total_spent=Sum("grand_total"),
    )
    last = orders.order_by("-placed_at").values_list("placed_at", flat=True).first()
    recency_days = (timezone.now() - last).days if last else None
    count = agg["order_count"] or 0
    if count >= 5 and recency_days is not None and recency_days <= 30:
        segment = "champion"
    elif count >= 3:
        segment = "loyal"
    elif count == 0:
        segment = "prospect"
    elif recency_days is not None and recency_days > 90:
        segment = "at_risk"
    else:
        segment = "regular"
    _log_decision(
        task_type=AIDecisionLog.TASK_RFM,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"user_id": user_id},
        output_summary={"segment": segment, "orders": count},
        provider="rule_engine",
        model_name="rfm-v1",
    )
    return {
        "user_id": user_id,
        "segment": segment,
        "recency_days": recency_days,
        "order_count": count,
        "total_spent": str(agg["total_spent"]) if agg["total_spent"] is not None else "0",
    }


def forecast_sales(*, days_ahead: int = 7) -> dict:
    """خط أساس موسمي بسيط: متوسط يومي آخر 30 يومًا × أيام الأسبوع.

    يُعرض كنطاق تقديري لا حقيقة — والقرار التجاري بشري دائمًا.
    """
    from apps.orders.models import Order

    days_ahead = min(max(int(days_ahead or 7), 1), 90)
    since = timezone.now() - timedelta(days=30)
    paid = Order.objects.filter(placed_at__gte=since).exclude(status__in={"pending_payment", "cancelled"})
    daily = paid.values("placed_at__date").annotate(revenue=Sum("grand_total")).order_by("placed_at__date")
    revenues = [row["revenue"] or Decimal("0") for row in daily]
    baseline = (sum(revenues, Decimal("0")) / len(revenues)) if revenues else Decimal("0")
    _log_decision(
        task_type=AIDecisionLog.TASK_FORECAST_SALES,
        risk_level=AIDecisionLog.LEVEL_0,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"days_ahead": days_ahead, "history_days": len(revenues)},
        output_summary={"daily_baseline": str(baseline)},
        provider="rule_engine",
        model_name="seasonal-baseline-v1",
    )
    return {
        "days_ahead": days_ahead,
        "daily_baseline_revenue": str(baseline),
        "expected_total": str(baseline * days_ahead),
        "history_points": len(revenues),
        "note": "تقدير خط أساس — القرار بشري، وليست قيمة مؤكدة",
    }


def forecast_inventory(*, horizon_days: int = 14) -> list[dict]:
    """تنبيه نفاد قواعدي: طلب يومي تاريخي مقابل المتاح — اقتراح فقط، بلا أي تعديل مخزون."""
    from apps.orders.models import OrderItem

    horizon_days = min(max(int(horizon_days or 14), 1), 90)
    since = timezone.now() - timedelta(days=30)
    demand = (
        OrderItem.objects.filter(order__placed_at__gte=since)
        .exclude(order__status__in={"pending_payment", "cancelled"})
        .values("variant_id")
        .annotate(units=Sum("quantity"))
    )
    demand_by_variant = {row["variant_id"]: int(row["units"] or 0) for row in demand}
    rows: list[dict] = []
    levels = StockLevel.objects.select_related("variant__product").all()
    for level in levels:
        units_30d = demand_by_variant.get(level.variant_id, 0)
        daily_demand = units_30d / 30 if units_30d else 0.0
        days_left = int(level.quantity_available / daily_demand) if daily_demand > 0 else None
        suggested = max(0, int(daily_demand * horizon_days) - level.quantity_available) if daily_demand > 0 else 0
        rows.append(
            {
                "variant_id": level.variant_id,
                "sku": level.variant.sku if level.variant else "",
                "quantity_available": level.quantity_available,
                "units_sold_30d": units_30d,
                "estimated_days_left": days_left,
                "suggested_reorder_qty": suggested,
                "below_threshold": level.quantity_available <= level.low_stock_threshold,
            }
        )
    rows.sort(key=lambda r: (r["estimated_days_left"] is None, r["estimated_days_left"] or 10**9))
    _log_decision(
        task_type=AIDecisionLog.TASK_FORECAST_INVENTORY,
        risk_level=AIDecisionLog.LEVEL_1,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"horizon_days": horizon_days},
        output_summary={"variants": len(rows), "awaiting_human_review": True},
        provider="rule_engine",
        model_name="inventory-baseline-v1",
    )
    return rows[:100]


def fraud_signal(*, user_id: int, window_minutes: int = 60) -> dict:
    """إشارة احتيال قواعدية قابلة للتفسير — تنبيه بشري فقط، ممنوع الحظر التلقائي."""
    from apps.orders.models import Order

    window_minutes = min(max(int(window_minutes or 60), 1), 1440)
    since = timezone.now() - timedelta(minutes=window_minutes)
    recent_orders = Order.objects.filter(user_id=user_id, placed_at__gte=since).count()
    signals: list[str] = []
    score = 0
    if recent_orders >= 5:
        signals.append("order_velocity_high")
        score += 40
    if recent_orders >= 10:
        signals.append("order_velocity_critical")
        score += 40
    level = "high" if score >= 80 else "medium" if score >= 40 else "low"
    _log_decision(
        task_type=AIDecisionLog.TASK_FRAUD_SIGNAL,
        risk_level=AIDecisionLog.LEVEL_1,
        status=AIDecisionLog.STATUS_SUGGESTED,
        input_summary={"user_id": user_id, "window_minutes": window_minutes},
        output_summary={"score": score, "level": level, "signals": signals, "human_review_required": True},
        provider="rule_engine",
        model_name="fraud-rules-v1",
    )
    return {
        "user_id": user_id,
        "score": score,
        "level": level,
        "signals": signals,
        "recent_orders": recent_orders,
        "human_review_required": True,
        "note": "إشارة للمراجعة البشرية فقط — لا حظر ولا مصادرة تلقائية",
    }


# ---------------------------------------------------------------------------
# 6) حوكمة: مفتاح الإيقاف وسجل القرارات (SEC-AI-07/08)
# ---------------------------------------------------------------------------
def set_kill_switch(*, task_type: str, is_enabled: bool, reason: str = "", actor=None) -> AIKillSwitch:
    if task_type not in {c for c, _ in AIDecisionLog.TASK_TYPES}:
        raise BusinessError("مهمة ذكاء غير معروفة", code="invalid_ai_task", status=400)
    switch, _ = AIKillSwitch.objects.update_or_create(
        task_type=task_type,
        defaults={"is_enabled": bool(is_enabled), "reason": reason[:255], "updated_by": actor},
    )
    audit(
        actor_type="user",
        actor_id=str(getattr(actor, "id", "")),
        action="ai.kill_switch.updated",
        entity_type="ai_kill_switch",
        entity_id=task_type,
        metadata={"enabled": bool(is_enabled)},
    )
    return switch
