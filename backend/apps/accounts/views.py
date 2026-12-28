"""عروض الحسابات: تسجيل عميل، دخول/خروج، تجديد، ملف شخصي، عناوين، أدوار.

الصلاحيات تُفحص على الخادم في كل طلب (SEC-APP-08). الموظفون لا يسجلون
ذاتيًا: حساباتهم ينشئها مدير النظام عبر إدارة المستخدمين لاحقًا/اللوحة.
"""

from __future__ import annotations

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import ROLE_ADMIN, HasRole, user_has_role
from apps.core.services import audit

from .models import Address, User
from .serializers import (
    AddressSerializer,
    AssignRoleSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    RefreshSerializer,
    RegisterSerializer,
    RoleSerializer,
    UserSerializer,
)
from .services import (
    assign_role,
    authenticate_user,
    create_refresh_session,
    ensure_roles,
    issue_access_token,
    register_customer,
    revoke_all_sessions,
    revoke_role,
    rotate_refresh,
)


def _client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _auth_payload(request, user):
    raw_refresh, _session = create_refresh_session(
        user, ip=_client_ip(request), user_agent=request.META.get("HTTP_USER_AGENT", "")
    )
    return {
        "access_token": issue_access_token(user),
        "refresh_token": raw_refresh,
        "token_type": "Token",
        "user": UserSerializer(user).data,
    }


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_customer(**serializer.validated_data)
        return Response(_auth_payload(request, user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            ip=_client_ip(request),
        )
        return Response(_auth_payload(request, user))


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, new_refresh = rotate_refresh(raw_token=serializer.validated_data["refresh_token"])
        return Response(
            {
                "access_token": issue_access_token(user),
                "refresh_token": new_refresh,
                "token_type": "Token",
            }
        )


class LogoutView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        revoke_all_sessions(request.user)
        audit(
            actor_type="user",
            actor_id=str(request.user.id),
            action="auth.logout",
            entity_type="user",
            entity_id=str(request.user.id),
            ip_address=_client_ip(request),
        )
        return Response({"detail": "تم تسجيل الخروج"}, status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        allowed = {"full_name": 150, "phone": 32}
        updates = {k: str(request.data[k])[:v] for k, v in allowed.items() if k in request.data}
        for field, value in updates.items():
            setattr(request.user, field, value)
        if updates:
            request.user.save(update_fields=[*updates.keys()])
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["current_password"]):
            return Response({"detail": "كلمة المرور الحالية غير صحيحة", "code": "invalid_credentials"}, status=401)
        user.set_password(serializer.validated_data["new_password"])
        from django.utils import timezone

        user.password_changed_at = timezone.now()
        user.save()
        revoke_all_sessions(user)  # إبطال كل الجلسات الأخرى فورًا (SEC-APP-11)
        audit(
            actor_type="user",
            actor_id=str(user.id),
            action="auth.password_changed",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=_client_ip(request),
        )
        return Response(_auth_payload(request, user))


class AddressListCreateView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = request.user.addresses.all()
        return Response(AddressSerializer(qs, many=True).data)

    def post(self, request):
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                request.user.addresses.filter(is_default=True).update(is_default=False)
            address = serializer.save(user=request.user)
        return Response(AddressSerializer(address).data, status=status.HTTP_201_CREATED)


class AddressDetailView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def _get(self, request, pk):
        # مالك العنوان فقط — منع IDOR (SEC-APP-04/09)
        return get_object_or_404(Address, pk=pk, user=request.user)

    def get(self, request, pk):
        return Response(AddressSerializer(self._get(request, pk)).data)

    def patch(self, request, pk):
        address = self._get(request, pk)
        serializer = AddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                request.user.addresses.filter(is_default=True).exclude(pk=pk).update(is_default=False)
            serializer.save()
        return Response(AddressSerializer(address).data)

    def delete(self, request, pk):
        address = self._get(request, pk)
        address.delete()
        audit(
            actor_type="user",
            actor_id=str(request.user.id),
            action="address.deleted",
            entity_type="address",
            entity_id=str(pk),
            ip_address=_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RolesListView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def get(self, request):
        ensure_roles()
        from .models import Role

        return Response(RoleSerializer(Role.objects.all(), many=True).data)


class AssignRevokeRoleView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def post(self, request, user_id):
        serializer = AssignRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(User, pk=user_id)
        assignment = assign_role(
            actor=request.user, target_user=target, role_code=serializer.validated_data["role_code"]
        )
        return Response({"detail": "تم إسناد الدور", "role": assignment.role.code})

    def delete(self, request, user_id):
        role_code = request.query_params.get("role_code", "")
        target = get_object_or_404(User, pk=user_id)
        revoke_role(actor=request.user, target_user=target, role_code=role_code)
        return Response({"detail": "تم إلغاء الدور"})


class AdminUsersView(APIView):
    """قائمة مستخدمين للمدير فقط — بلا كلمات مرور أو بصمات (SEC-APP-09)."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def get(self, request):
        qs = User.objects.all().order_by("-date_joined")[:200]
        return Response(UserSerializer(qs, many=True).data)


def is_admin(user) -> bool:
    return user_has_role(user, ROLE_ADMIN)
