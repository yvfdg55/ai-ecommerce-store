"""خدمات الإشعارات: إنشاء من قالب، إرسال بريد فعلي، وقراءة داخل التطبيق."""

from __future__ import annotations

import logging
from string import Template

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.core.services import audit

from .models import Notification, NotificationTemplate

logger = logging.getLogger(__name__)


def _render(template_text: str, context: dict) -> str:
    """تعويض آمن بقيم السياق فقط — لا تنفيذ تعبيرات (ضد حقن القوالب)."""
    safe_context = {k: str(v) for k, v in (context or {}).items()}
    return Template(template_text or "").safe_substitute(safe_context)


@transaction.atomic
def notify(
    *,
    user=None,
    email: str = "",
    template_code: str,
    channel: str = "in_app",
    context: dict | None = None,
    subject_override: str = "",
    reference_type: str = "",
    reference_id: str = "",
) -> Notification:
    template = NotificationTemplate.objects.filter(code=template_code, is_active=True).first()
    raw_subject = subject_override or (template.subject if template else template_code)
    subject = _render(raw_subject, context or {})
    body = _render(template.body_template if template else "", context or {})
    notification = Notification.objects.create(
        user=user,
        recipient_email=email or (user.email if user else ""),
        channel=channel,
        template_code=template_code,
        subject=subject,
        body=body,
        reference_type=reference_type,
        reference_id=str(reference_id),
    )
    if channel == "email" and notification.recipient_email:
        deliver_email(notification)
    return notification


def deliver_email(notification: Notification) -> bool:
    """إرسال بريد فعلي مع توثيق النجاح/الفشل — فشل البريد لا يسقط العملية الأم."""
    try:
        sent = send_mail(
            subject=notification.subject or "إشعار",
            message=notification.body or "",
            from_email=None,
            recipient_list=[notification.recipient_email],
            fail_silently=False,
        )
    except Exception:  # noqa: BLE001 — التوثيق هنا هو الضابط
        logger.exception("Notification email failed id=%s", notification.id)
        notification.status = Notification.STATUS_FAILED
        notification.failure_reason = "email_send_failed"
        notification.save(update_fields=["status", "failure_reason", "updated_at"])
        return False
    notification.status = Notification.STATUS_SENT if sent else Notification.STATUS_FAILED
    notification.sent_at = timezone.now() if sent else None
    notification.failure_reason = "" if sent else "email_not_sent"
    notification.save(update_fields=["status", "sent_at", "failure_reason", "updated_at"])
    return bool(sent)


@transaction.atomic
def mark_read(*, notification: Notification, user) -> Notification:
    if notification.user_id != user.id:
        raise PermissionError("ليس إشعارك")
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    audit(
        actor_type="user",
        actor_id=str(user.id),
        action="notification.read",
        entity_type="notification",
        entity_id=str(notification.id),
    )
    return notification
