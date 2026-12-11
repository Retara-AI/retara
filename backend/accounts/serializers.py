from typing import Any

from rest_framework import serializers

from .exceptions import RetaraAPIError
from .models import RoleCode, User

MIN_PASSWORD_LENGTH = 12

PASSWORD_STRENGTH_MESSAGE = (
    "Password must be at least 12 characters, including a number and a symbol."
)


def check_password_strength(password: str) -> None:
    """Single source of truth for the password policy (sign-up and reset)."""
    has_number = any(character.isdigit() for character in password)
    has_symbol = any(not character.isalnum() for character in password)
    if len(password) < MIN_PASSWORD_LENGTH or not has_number or not has_symbol:
        raise RetaraAPIError("weak_password", PASSWORD_STRENGTH_MESSAGE)


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(
        max_length=254,
        trim_whitespace=True,
        allow_blank=False,
    )
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
        allow_blank=False,
    )
    email = serializers.EmailField(
        max_length=254,
        trim_whitespace=True,
    )
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )
    terms_accepted = serializers.BooleanField()
    privacy_accepted = serializers.BooleanField()

    def validate_full_name(self, value: str) -> str:
        full_name = value.strip()
        if not full_name:
            raise RetaraAPIError("validation_error", "Full name is required.")
        return full_name

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("terms_accepted") or not attrs.get("privacy_accepted"):
            raise RetaraAPIError(
                "consent_required",
                (
                    "Terms of service and privacy consent must be accepted "
                    "before the account is created."
                ),
            )

        email = attrs["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise RetaraAPIError(
                "email_taken",
                "An account with this email already exists.",
            )

        password = attrs["password"]
        check_password_strength(password)

        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    """Identifies the account for a reset link. Never reveals whether it exists."""

    email = serializers.EmailField(
        max_length=254,
        trim_whitespace=True,
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(
        max_length=64,
        trim_whitespace=True,
        allow_blank=False,
    )
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )

    def validate_password(self, value: str) -> str:
        check_password_strength(value)
        return value


ALLOWED_ADMIN_CREATED_ROLES: tuple[str, ...] = (
    RoleCode.CLINIC_ADMIN,
    RoleCode.PHARMACY_USER,
)


class SuperAdminAccountCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(
        max_length=254,
        trim_whitespace=True,
    )
    username = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
        allow_blank=False,
        validators=[User.username_validator],
    )
    role = serializers.CharField(
        max_length=20,
        trim_whitespace=True,
        allow_blank=False,
    )
    full_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        default="",
    )
    name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        default="",
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_username(self, value: str) -> str:
        username = value.strip()
        if not username:
            raise RetaraAPIError("validation_error", "Username is required.")
        return username

    def validate_role(self, value: str) -> str:
        return value.strip().lower()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["role"] not in ALLOWED_ADMIN_CREATED_ROLES:
            raise RetaraAPIError(
                "invalid_role",
                "Role must be either 'clinic_admin' or 'pharmacy_user'.",
            )

        if User.objects.filter(email__iexact=attrs["email"]).exists():
            raise RetaraAPIError(
                "email_taken",
                "An account with this email already exists.",
            )

        if User.objects.filter(username=attrs["username"]).exists():
            raise RetaraAPIError(
                "username_taken",
                "An account with this username already exists.",
            )

        return attrs


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.code,
        "must_change_password": user.must_change_password,
    }
