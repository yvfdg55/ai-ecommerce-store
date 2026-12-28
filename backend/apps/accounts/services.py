"""خدمات الحسابات: تسجيل، دخول بقفل تدريجي، جلسات تجديد، إدارة أدوار.

قرارات الأمان: توكن وصول قصير + تجديد دوّار قابل للإبطال، قفل حساب
بعد محاولات فاشلة، إبطال كل الجلسات عند تغيير الدور أو كلمة المرور.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.core.exceptions import BusinessError
from apps.core.permissions import ALL_ROLES
from apps.core.services import audit

from .models import RefreshSession, Role, UserRole

User = get_user_model()

REFRESH_DAYS = 7
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15
# أدوار قابلة للإسناد عبر API (عدا guest الخ.
ASSIGNABLE_ROLES = [r for r in ALL_ROLES if r != "guest"]


def ensure_roles() -> dict[str, Role]:
    """إنشاء الأدوار الثمانية المعتمدة إن غابت — تُستدعى في التسجيل والإدارة."""
    names = {
        "guest": "زائر",
        "customer": "عميل",
        "support_agent": "موظف دعم",
        "product_manager": "مدير منتجات",
        "inventory_manager": "مسؤول مخزون",
        "marketing_manager": "مسؤول تسويق",
        "finance_manager": "مدير مالي",
        "administrator": "مدير نظام",
    }
    roles = {}
    for code, name in names.items():
        role, _ = Role.objects.get_or_create(code=code, defaults={"name_ar": name})
        roles[code] = role
    return roles


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_refresh_session(user, *, ip: str | None = None, user_agent: str = "") -> tuple[str, RefreshSession]:
    raw = secrets.token_urlsafe(48)
    session = RefreshSession.objects.create(
        user=user,
        token_hash=hash_token(raw),
        token_version=user.token_version,
        expires_at=timezone.now() + timedelta(days=REFRESH_DAYS),
        ip_address=ip or None,
        user_agent=(user_agent or "")[:255],
    )
    return raw, session


def issue_access_token(user) -> str:
    token, _ = Token.objects.get_or_create(user=user)
    return token.key


def register_customer(*, email: str, password: str, full_name: str = "", phone: str = ""):
    """تسجيل عميل جديد بدور customer — بلا تسجيل ذاتي للموظفين (SEC)."""
    email = email.strip().lower()
    if User.objects.filter(email__iexact=email).exists():
        raise BusinessError("هذا البريد مسجل مسبقًا", code="email_taken", status=409)
    with transaction.atomic():
        user = User.objects.create_user(email=email, password=password, full_name=full_name, phone=phone)
        roles = ensure_roles()
        UserRole.objects.create(user=user, role=roles["customer"], is_active=True)
        audit(
            actor_type="user",
            actor_id=str(user.id),
            action="account.registered",
            entity_type="user",
            entity_id=str(user.id),
        )
    return user


def authenticate_user(*, email: str, password: str, ip: str | None = None) -> User:
    """مصادقة مع قفل تدريجي ضد التخمين (SEC-APP-11/12)."""
    try:
        user = User.objects.get(email__iexact=email.strip().lower())
    except User.DoesNotExist:
        raise BusinessError("بيانات الدخول غير صحيحة", code="invalid_credentials", status=401) from None
    now = timezone.now()
    if user.locked_until and user.locked_until > now:
        raise BusinessError("الحساب مقفل مؤقتًا لكثرة المحاولات الفاشلة", code="account_locked", status=423)
    if not user.is_active:
        raise BusinessError("الحساب غير نشط", code="account_inactive", status=403)
    if not user.check_password(password):
        user.failed_login_count += 1
        if user.failed_login_count >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            user.failed_login_count = 0
        user.save(update_fields=["failed_login_count", "locked_until"])
        audit(
            actor_type="user",
            actor_id=str(user.id),
            action="auth.login_failed",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip,
        )
        raise BusinessError("بيانات الدخول غير صحيحة", code="invalid_credentials", status=401)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login = now
    user.last_login_ip = ip or None
    user.save(update_fields=["failed_login_count", "locked_until", "last_login", "last_login_ip"])
    audit(
        actor_type="user",
        actor_id=str(user.id),
        action="auth.login",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip,
    )
    return user


def rotate_refresh(*, raw_token: str) -> tuple[User, str]:
    """تدوير توكن التجديد: إبطال القديم وإصدار جديد. إعادة استخدام ملغى = رفض."""
    session = RefreshSession.objects.select_related("user").filter(token_hash=hash_token(raw_token)).first()
    if session is None or not session.is_valid_now:
        raise BusinessError("جلسة التجديد غير صالحة", code="invalid_refresh", status=401)
    with transaction.atomic():
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at", "updated_at"])
        new_raw, _ = create_refresh_session(session.user, ip=session.ip_address, user_agent=session.user_agent)
    return session.user, new_raw


def revoke_all_sessions(user) -> None:
    """إبطال كل جلسات المستخدم وتوكناته — عند تغيير الدور/كلمة المرور/الإلغاء."""
    RefreshSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    Token.objects.filter(user=user).delete()
    user.token_version += 1
    user.save(update_fields=["token_version", "updated_at"] if hasattr(user, "updated_at") else ["token_version"])


def assign_role(*, actor, target_user, role_code: str) -> UserRole:
    """إسناد دور — مدير نظام فقط يصل هنا من طبقة العرض. يبطل جلسات الهدف."""
    if role_code not in ASSIGNABLE_ROLES:
        raise BusinessError("دور غير معروف", code="unknown_role", status=400)
    roles = ensure_roles()
    role = roles[role_code]
    if not role.is_active:
        raise BusinessError("الدور غير نشط", code="role_inactive", status=409)
    with transaction.atomic():
        assignment, _created = UserRole.objects.get_or_create(
            user=target_user, role=role, defaults={"is_active": True, "granted_by": actor}
        )
        if not assignment.is_active:
            assignment.is_active = True
            assignment.granted_by = actor
            assignment.save(update_fields=["is_active", "granted_by", "updated_at"])
        revoke_all_sessions(target_user)
        audit(
            actor_type="user",
            actor_id=str(actor.id),
            action="role.assigned",
            entity_type="user",
            entity_id=str(target_user.id),
            metadata={"role": role_code},
        )
    return assignment


def revoke_role(*, actor, target_user, role_code: str) -> None:
    with transaction.atomic():
        UserRole.objects.filter(user=target_user, role__code=role_code).update(is_active=False)
        revoke_all_sessions(target_user)
        audit(
            actor_type="user",
            actor_id=str(actor.id),
            action="role.revoked",
            entity_type="user",
            entity_id=str(target_user.id),
            metadata={"role": role_code},
        )
