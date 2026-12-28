"""واجهة مزودي الذكاء الاصطناعي — Ports & Adapters (ADR-006).

العقد: توليد نصي مقيد بالمصادر، وتضمينات اختيارية. لا تفاصيل مزود تتسرب للنواة.
المزود التجريبي المحلي حتمي وآمن للاختبارات: لا شبكة، لا مفاتيح حقيقية،
ولا ينفذ أي إجراء — يعيد نصًا مرشحًا للتحقق الخادمي فقط (SEC-AI-01/02).
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field


@dataclass
class GenerationResult:
    text: str
    provider: str
    model: str
    usage: dict = field(default_factory=dict)
    grounded: bool = True  # هل النص مبني على المصادر الممررة فقط؟


class AIProvider:
    """عقد موحد — المزود الحقيقي (D-10) يُستبدل هنا دون لمس خدمات النواة."""

    name = "base"
    model = "base"

    def generate(self, *, system_prompt: str, user_prompt: str, sources: list[str]) -> GenerationResult:
        raise NotImplementedError

    def embed(self, *, text: str) -> list[float]:
        raise NotImplementedError


class MockAIProvider(AIProvider):
    """مزود تجريبي: يلخص المصادر حرفيًا — لا يخترع سعرًا أو مواصفة أبدًا.

    إن غابت المصادر يصرّح بعدم التوفر (قاعدة صلبة في وثيقة 10 القسم 3)،
    ولا يولّد أي ادعاء حر. سلوك الفشل يُضبط بـ MOCK_AI_OUTCOME لاختبارات
    المرونة: ok (افتراضي) / timeout / error.
    """

    name = "mock"
    model = "mock-grounded-1"

    def _outcome(self) -> str:
        outcome = os.environ.get("MOCK_AI_OUTCOME", "ok")
        return outcome if outcome in {"ok", "timeout", "error"} else "ok"

    def generate(self, *, system_prompt: str, user_prompt: str, sources: list[str]) -> GenerationResult:
        if self._outcome() == "timeout":
            raise TimeoutError("mock_ai_timeout")
        if self._outcome() == "error":
            raise RuntimeError("mock_ai_unavailable")
        clean_sources = [re.sub(r"\s+", " ", (s or "")).strip()[:500] for s in sources if (s or "").strip()]
        if not clean_sources:
            text = "المعلومة غير متوفرة لديّ حاليًا. يمكن البحث في المتجر أو التواصل مع الدعم."
            return GenerationResult(text=text, provider=self.name, model=self.model, grounded=False)
        joined = " | ".join(clean_sources[:5])
        text = f"بناءً على بيانات المتجر المتاحة: {joined}"
        return GenerationResult(
            text=text,
            provider=self.name,
            model=self.model,
            usage={"prompt_chars": len(user_prompt), "sources": len(clean_sources)},
            grounded=True,
        )

    def embed(self, *, text: str) -> list[float]:
        """تضمين حتمي تجريبي (بصمة قابلة للتكرار) — ليس نموذجًا دلاليًا حقيقيًا."""
        digest = hashlib.sha256((text or "").encode("utf-8")).digest()
        return [byte / 255.0 for byte in digest[:16]]


def get_ai_provider() -> AIProvider:
    """اختيار المزود من البيئة — الافتراضي التجريبي المحلي الآمن."""
    name = os.environ.get("AI_PROVIDER", "mock").lower()
    if name == "mock":
        return MockAIProvider()
    # أي مزود حقيقي يتطلب مفتاحًا من مدير الأسرار واعتماد D-10 قبل التفعيل.
    raise RuntimeError(f"مزود ذكاء غير مُفعّل: {name!r} — راجع قرار D-10")
