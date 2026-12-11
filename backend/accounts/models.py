from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class RoleCode(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin"
    CLINIC_ADMIN = "clinic_admin", "Clinic Administrator"
    DOCTOR = "doctor", "Doctor"
    PHARMACY_USER = "pharmacy_user", "Pharmacy User"
    PATIENT = "patient", "Patient"


SEEDED_ROLES: tuple[tuple[str, str], ...] = (
    (RoleCode.SUPER_ADMIN, "Super Admin"),
    (RoleCode.CLINIC_ADMIN, "Clinic Administrator"),
    (RoleCode.DOCTOR, "Doctor"),
    (RoleCode.PHARMACY_USER, "Pharmacy User"),
    (RoleCode.PATIENT, "Patient"),
)


class Role(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.name


class UserManager(BaseUserManager["User"]):
    def get_queryset(self) -> models.QuerySet["User"]:
        return super().get_queryset().select_related("role")

    def create_user(
        self,
        username: str,
        email: str,
        password: str | None = None,
        role_code: str = RoleCode.PATIENT,
        **extra_fields: Any,
    ) -> "User":
        if not username or not username.strip():
            raise ValueError("Username must be provided.")
        if not email or not email.strip():
            raise ValueError("Email address must be provided.")

        normalized_username = username.strip()
        normalized_email = email.strip().lower()

        role = extra_fields.pop("role", None)
        if role is None:
            try:
                role = Role.objects.get(code=role_code)
            except Role.DoesNotExist as exc:
                raise ValueError(f"Unknown role code: {role_code}") from exc

        user = self.model(
            username=normalized_username,
            email=normalized_email,
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        username: str,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_email_verified", True)

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(
            username=username,
            email=email,
            password=password,
            role_code=RoleCode.SUPER_ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):
    username_validator = UnicodeUsernameValidator()

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="users",
    )
    created_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_users",
    )
    username = models.CharField(
        max_length=150,
        unique=True,
        validators=[username_validator],
    )
    email = models.EmailField(max_length=254, unique=True)
    # What the person typed at sign-up. Blank (not null) so accounts created
    # before this column existed — and seeded dev accounts — stay valid.
    full_name = models.CharField(max_length=150, blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_email_verified = models.BooleanField(default=False)
    must_change_password = models.BooleanField(default=False)
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="user_email_lower_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(failed_login_attempts__gte=0),
                name="user_failed_login_attempts_gte_0",
            ),
        ]
        indexes = [
            models.Index(Lower("email"), name="user_email_lower_idx"),
        ]

    @property
    def is_staff(self) -> bool:
        return bool(self.role_id and self.role.code == RoleCode.SUPER_ADMIN)

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.username = self.username.strip()
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.username


EMAIL_VERIFICATION_TOKEN_TTL = timedelta(hours=24)
PASSWORD_RESET_TOKEN_TTL = timedelta(hours=1)


class ConsentRecord(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consent_record",
    )
    terms_accepted = models.BooleanField(default=False)
    privacy_accepted = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Consent for {self.user_id}"


class EmailToken(models.Model):
    class Purpose(models.TextChoices):
        VERIFY = "verify", "Verify email"
        PASSWORD_RESET = "password_reset", "Password reset"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_tokens",
    )
    token = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(
        max_length=16,
        choices=Purpose.choices,
        default=Purpose.VERIFY,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["token", "purpose"], name="emailtoken_token_purpose_idx"),
        ]

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and timezone.now() < self.expires_at

    @classmethod
    def issue(
        cls,
        user: User,
        purpose: str = Purpose.VERIFY,
        ttl: timedelta = EMAIL_VERIFICATION_TOKEN_TTL,
    ) -> "EmailToken":
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(32),
            purpose=purpose,
            expires_at=timezone.now() + ttl,
        )

    def __str__(self) -> str:
        return f"{self.get_purpose_display()} token for {self.user_id}"
