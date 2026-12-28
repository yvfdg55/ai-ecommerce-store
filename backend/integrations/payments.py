"""واجهة مزود دفع واحدة خلف محوّل — التجريبي هنا، والحقيقي يُستبدل دون لمس المنطق.

العقد: إنشاء عملية (idempotency عند المزود)، واستعلام حالة، واسترداد،
وتحقق توقيع Webhook على الحمولة الخام (SEC-PAY-02/03).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import uuid
from dataclasses import dataclass


@dataclass
class ChargeResult:
    provider_payment_id: str
    status: str  # pending/succeeded/failed
    checkout_url: str = ""
    failure_reason: str = ""


class PaymentProvider:
    name = "base"

    def create_charge(self, *, amount: str, currency: str, idempotency_key: str, metadata: dict) -> ChargeResult:
        raise NotImplementedError

    def fetch_charge(self, provider_payment_id: str) -> ChargeResult:
        raise NotImplementedError

    def create_refund(self, *, provider_payment_id: str, amount: str, idempotency_key: str) -> str:
        raise NotImplementedError

    def verify_signature(self, *, payload: bytes, signature: str) -> bool:
        raise NotImplementedError


class MockPaymentProvider(PaymentProvider):
    """مزود تجريبي محلي: حتمي وآمن للاختبارات — لا يلمس شبكة ولا مالًا حقيقيًا.

    السلوك يُضبط بمتغير MOCK_PAYMENT_OUTCOME (pending افتراضيًا؛
    succeeded/failed للاختبارات)، والتوقيع HMAC-SHA256 بمفتاح بيئة.
    """

    name = "mock"

    def _secret(self) -> str:
        return os.environ.get("PAYMENT_WEBHOOK_SECRET", "mock-webhook-secret-for-dev-only")

    def create_charge(self, *, amount, currency, idempotency_key, metadata) -> ChargeResult:
        provider_id = f"mock_{uuid.uuid4().hex[:16]}"
        outcome = os.environ.get("MOCK_PAYMENT_OUTCOME", "pending")
        if outcome not in {"pending", "succeeded", "failed"}:
            outcome = "pending"
        return ChargeResult(
            provider_payment_id=provider_id,
            status=outcome,
            checkout_url=f"https://mock-pay.example/checkout/{provider_id}",
            failure_reason="رفض تجريبي" if outcome == "failed" else "",
        )

    def fetch_charge(self, provider_payment_id: str) -> ChargeResult:
        outcome = os.environ.get("MOCK_PAYMENT_OUTCOME", "pending")
        if outcome not in {"pending", "succeeded", "failed"}:
            outcome = "pending"
        return ChargeResult(provider_payment_id=provider_payment_id, status=outcome)

    def create_refund(self, *, provider_payment_id, amount, idempotency_key) -> str:
        return f"mock_refund_{uuid.uuid4().hex[:16]}"

    def sign_payload(self, payload: bytes) -> str:
        return hmac.new(self._secret().encode(), payload, hashlib.sha256).hexdigest()

    def verify_signature(self, *, payload: bytes, signature: str) -> bool:
        expected = self.sign_payload(payload)
        return hmac.compare_digest(expected, (signature or "").strip().lower())


def get_payment_provider() -> PaymentProvider:
    provider_name = os.environ.get("PAYMENT_PROVIDER", "mock").lower()
    if provider_name == "mock":
        return MockPaymentProvider()
    raise RuntimeError(f"مزود دفع غير مدعوم: {provider_name}")
