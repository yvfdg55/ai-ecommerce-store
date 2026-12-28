"""صلاحيات الأدوار الثمانية — فحص خادمي على المسار والكائن معًا."""

from __future__ import annotations

from rest_framework.permissions import BasePermission

# أسماء الأدوار المعتمدة (وثيقة 07 القسم 4)
ROLE_GUEST = "guest"
ROLE_CUSTOMER = "customer"
ROLE_SUPPORT = "support_agent"
ROLE_PRODUCT = "product_manager"
ROLE_INVENTORY = "inventory_manager"
ROLE_MARKETING = "marketing_manager"
ROLE_FINANCE = "finance_manager"
ROLE_ADMIN = "administrator"

ALL_ROLES = [
    ROLE_GUEST,
    ROLE_CUSTOMER,
    ROLE_SUPPORT,
    ROLE_PRODUCT,
    ROLE_INVENTORY,
    ROLE_MARKETING,
    ROLE_FINANCE,
    ROLE_ADMIN,
]


def user_has_role(user, role: str) -> bool:
    """فحص دور عبر جدول الإسناد — يتطلب دورًا وإسنادًا نشطَين معًا."""
    if not getattr(user, "is_authenticated", False):
        return role == ROLE_GUEST
    if getattr(user, "is_superuser", False):
        return True
    from apps.accounts.models import UserRole

    return UserRole.objects.filter(user=user, role__code=role, role__is_active=True, is_active=True).exists()


class HasRole(BasePermission):
    """صلاحية حسب دور واحد أو أكثر تُمرَّر كخاصية view.required_roles."""

    message = "ليس لديك صلاحية تنفيذ هذه العملية"

    def has_permission(self, request, view) -> bool:  # noqa: ANN001
        roles = getattr(view, "required_roles", [])
        if not roles:
            return True
        return any(user_has_role(request.user, r) for r in roles)


class IsOwnerOrRole(BasePermission):
    """مالك الكائن أو دور مخول — يمنع IDOR حتى مع تخمين المعرفات."""

    message = "لا يمكنك الوصول إلى هذا العنصر"

    def has_object_permission(self, request, view, obj) -> bool:  # noqa: ANN001
        roles = getattr(view, "owner_bypass_roles", [])
        if any(user_has_role(request.user, r) for r in roles):
            return True
        owner = getattr(obj, "owner", None)
        if owner is None:
            owner = getattr(obj, "user", None)
        return owner is not None and request.user.is_authenticated and owner.pk == request.user.pk
