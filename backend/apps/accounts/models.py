"""نماذج الحسابات: مستخدم مخصص وأدوار وإسناد نشط وعناوين.

التصميم: Role(code, is_active) منفصل عن UserRole(user, role, is_active)
مع قيد فريد جزئي يمنع أكثر من إسناد نشط لنفس الدور.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel


class UserManager(BaseUserManager):
    def create_user(self, email: str, password: str | None = None, **extra):
        if not email:
            raise ValueError("البريد الإلكتروني مطلوب")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if not (extra.get("is_staff") and extra.get("is_superuser")):
            raise ValueError("المستخدم الخارق يتطلب is_staff و is_superuser")
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    token_version = models.PositiveIntegerField(default=0)  # يُرفع عند تغيير الدور/كلمة المرور لإبطال الجلسات
    failed_login_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        return self.full_name or self.email


class Role(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True, db_index=True)
    name_ar = models.CharField(max_length=64)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class UserRole(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="user_roles")
    is_active = models.BooleanField(default=True)
    granted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="roles_granted")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "role"],
                condition=models.Q(is_active=True),
                name="unique_active_user_role",
            )
        ]
        ordering = ["user", "role__code"]

    def __str__(self) -> str:
        return f"{self.user} -> {self.role.code}"

    def clean(self) -> None:
        if not self.role.is_active and self.is_active:
            raise ValidationError("لا يمكن إسناد دور غير نشط")
        super().clean()


class Address(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=64, blank=True)
    recipient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32)
    country = models.CharField(max_length=2, default="EG")
    city = models.CharField(max_length=64)
    area = models.CharField(max_length=64, blank=True)
    street = models.CharField(max_length=255)
    building = models.CharField(max_length=64, blank=True)
    apartment = models.CharField(max_length=64, blank=True)
    notes = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="unique_default_address_per_user",
            )
        ]
        ordering = ["-is_default", "created_at"]

    def __str__(self) -> str:
        return f"{self.recipient_name} - {self.city}"


class RefreshSession(TimeStampedModel):
    """جلسة تجديد قابلة للإبطال — تُخزن بصمتها فقط لا التوكن نفسه."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refresh_sessions")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    token_version = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"session:{self.user_id}"

    @property
    def is_valid_now(self) -> bool:
        from django.utils import timezone

        return (
            self.revoked_at is None
            and self.expires_at > timezone.now()
            and self.token_version == self.user.token_version
        )
