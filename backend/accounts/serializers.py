from datetime import timedelta
import re
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .exceptions import RetaraAPIError
from .models import AvailabilitySlot, Clinic, Doctor, Patient, RoleCode, User

MIN_PASSWORD_LENGTH: int = settings.PASSWORD_MIN_LENGTH

PASSWORD_STRENGTH_MESSAGE = (
    f"Password must be at least {MIN_PASSWORD_LENGTH} characters, "
    "including a number and a symbol."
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


class ResendVerificationEmailSerializer(serializers.Serializer):
    """Identifies the account for a fresh verification link. Never reveals existence."""

    email = serializers.EmailField(
        max_length=254,
        trim_whitespace=True,
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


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


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )
    new_password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.code,
        "must_change_password": user.requires_password_change,
    }


def _normalize_fee_field(attrs: dict[str, Any]) -> dict[str, Any]:
    if "fee" in attrs and "consultation_fee" not in attrs:
        attrs["consultation_fee"] = attrs.pop("fee")
    elif "fee" in attrs and "consultation_fee" in attrs:
        attrs.pop("fee")
    return attrs


class _DoctorOptionalProfileSerializer(serializers.Serializer):
    specialty = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    city = serializers.CharField(
        max_length=80,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    consultation_fee = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        allow_null=True,
    )
    fee = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        allow_null=True,
    )
    license_number = serializers.CharField(
        max_length=60,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    experience_years = serializers.IntegerField(
        min_value=0,
        max_value=80,
        required=False,
        allow_null=True,
    )
    bio = serializers.CharField(
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )


class ClinicDoctorCreateSerializer(_DoctorOptionalProfileSerializer):
    """Validates Clinic Administrator requests to provision a clinic doctor account."""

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
    full_name = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
        allow_blank=False,
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_username(self, value: str) -> str:
        username = value.strip()
        if not username:
            raise RetaraAPIError("validation_error", "Username is required.")
        return username

    def validate_full_name(self, value: str) -> str:
        full_name = value.strip()
        if not full_name:
            raise RetaraAPIError("validation_error", "Full name is required.")
        return full_name

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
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

        return _normalize_fee_field(attrs)


MIN_SLOT_DURATION = timedelta(minutes=45)


class AvailabilitySlotInputSerializer(serializers.Serializer):
    slot_start = serializers.DateTimeField()
    slot_end = serializers.DateTimeField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        existing = self.context.get("existing_slot")
        slot_start = attrs.get("slot_start", getattr(existing, "slot_start", None))
        slot_end = attrs.get("slot_end", getattr(existing, "slot_end", None))
        if slot_start is not None and slot_end is not None:
            if slot_end <= slot_start:
                raise RetaraAPIError(
                    "invalid_availability",
                    "Each availability slot must end after it starts.",
                )
            existing_slots = self.context.get("existing_slots")
            is_unchanged_existing = (
                existing_slots is not None
                and (slot_start, slot_end) in existing_slots
            )
            if not is_unchanged_existing:
                if slot_start <= timezone.now():
                    raise RetaraAPIError(
                        "invalid_availability",
                        "Availability slot start time must be in the future.",
                    )
                if slot_end - slot_start < MIN_SLOT_DURATION:
                    raise RetaraAPIError(
                        "invalid_availability",
                        "Each availability slot must be at least 45 minutes long.",
                    )
        return attrs


class PatientProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", max_length=150)
    age = serializers.IntegerField(read_only=True, allow_null=True)
    diabetes = serializers.BooleanField(required=False, allow_null=True)
    hypertension = serializers.BooleanField(required=False, allow_null=True)
    allergies = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, trim_whitespace=True
    )
    medications = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, trim_whitespace=True
    )
    health_notes = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, trim_whitespace=True
    )

    class Meta:
        model = Patient
        fields = (
            "full_name",
            "date_of_birth",
            "age",
            "gender",
            "phone",
            "city",
            "diabetes",
            "hypertension",
            "allergies",
            "medications",
            "health_notes",
        )

    def to_internal_value(self, data):
        # DRF normally silently drops unknown and read-only fields.
        if isinstance(data, dict):
            errors = {}
            bool_fields = {"diabetes", "hypertension"}
            for key, value in data.items():
                field = self.fields.get(key)
                if field is None or field.read_only:
                    errors[key] = ["This field cannot be edited."]
                elif key in bool_fields:
                    if value is not None and not isinstance(value, bool):
                        errors[key] = ["Expected a boolean or null."]
                elif value is not None and not isinstance(value, str):
                    errors[key] = ["Expected a string."]
                elif key == "date_of_birth" and value is not None:
                    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                        errors[key] = ["Enter a date in YYYY-MM-DD format."]
            if errors:
                raise serializers.ValidationError(errors)
        return super().to_internal_value(data)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Provide at least one profile field.")
        return attrs


class PatientHealthInfoSerializer(serializers.ModelSerializer):
    """Read-only clinical health summary for authorized doctors."""

    patient_id = serializers.IntegerField(source="id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    age = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Patient
        fields = (
            "patient_id",
            "full_name",
            "age",
            "gender",
            "diabetes",
            "hypertension",
            "allergies",
            "medications",
            "health_notes",
            "updated_at",
        )


class DoctorProfileUpdateSerializer(_DoctorOptionalProfileSerializer):
    full_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    availability = serializers.ListField(
        child=AvailabilitySlotInputSerializer(),
        required=False,
    )

    def validate_availability(
        self, slots: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        ordered = sorted(slots, key=lambda item: item["slot_start"])
        for idx in range(1, len(ordered)):
            if ordered[idx]["slot_start"] < ordered[idx - 1]["slot_end"]:
                raise RetaraAPIError(
                    "overlapping_availability",
                    "Availability slots cannot overlap.",
                )
        return ordered

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return _normalize_fee_field(attrs)


def serialize_availability_slot(slot: AvailabilitySlot) -> dict[str, Any]:
    return {
        "id": slot.id,
        "slot_start": slot.slot_start.isoformat(),
        "slot_end": slot.slot_end.isoformat(),
    }


def _serialize_availability(doctor: Doctor) -> list[dict[str, Any]]:
    return [serialize_availability_slot(slot) for slot in doctor.availability_slots.all()]


def serialize_doctor_profile(doctor: Doctor) -> dict[str, Any]:
    fee_str = (
        f"{doctor.consultation_fee:.2f}"
        if doctor.consultation_fee is not None
        else None
    )
    return {
        "id": doctor.id,
        "user_id": doctor.user_id,
        "username": doctor.user.username,
        "email": doctor.user.email,
        "full_name": doctor.full_name,
        "clinic_id": doctor.clinic_id,
        "clinic_name": doctor.clinic.name,
        "specialty": doctor.specialty,
        "city": doctor.city,
        "consultation_fee": fee_str,
        "fee": fee_str,
        "license_number": doctor.license_number,
        "experience_years": doctor.experience_years,
        "bio": doctor.bio,
        "availability": _serialize_availability(doctor),
        "is_active": doctor.is_active,
        "created_at": doctor.created_at.isoformat(),
        "updated_at": doctor.updated_at.isoformat(),
    }


def serialize_clinic_doctor(doctor: Doctor) -> dict[str, Any]:
    """Serialize a clinic doctor row for the Clinic Administrator roster."""
    return {
        "id": doctor.id,
        "user_id": doctor.user_id,
        "username": doctor.user.username,
        "email": doctor.user.email,
        "full_name": doctor.full_name,
        "clinic_id": doctor.clinic_id,
        "clinic_name": doctor.clinic.name,
        "specialty": doctor.specialty,
        "license_number": doctor.license_number,
        "availability": _serialize_availability(doctor),
        "is_active": doctor.is_active,
        "user_is_active": doctor.user.is_active,
        "must_change_password": doctor.user.must_change_password,
        "created_at": doctor.created_at.isoformat(),
        "updated_at": doctor.updated_at.isoformat(),
    }


def serialize_public_doctor(doctor: Doctor) -> dict[str, Any]:
    fee_str = (
        f"{doctor.consultation_fee:.2f}"
        if doctor.consultation_fee is not None
        else None
    )
    return {
        "id": doctor.id,
        "full_name": doctor.full_name,
        "clinic_id": doctor.clinic_id,
        "clinic_name": doctor.clinic.name,
        "specialty": doctor.specialty,
        "city": doctor.city,
        "consultation_fee": fee_str,
        "fee": fee_str,
        "experience_years": doctor.experience_years,
        "bio": doctor.bio,
        "availability": _serialize_availability(doctor),
        "is_active": doctor.is_active,
    }


def serialize_public_clinic(clinic: Clinic) -> dict[str, Any]:
    """Serialize ERD-backed public Clinic fields and active-doctor specialty summary."""
    active_doctors = getattr(clinic, "active_doctors", None)
    if active_doctors is None:
        active_doctors = list(
            clinic.doctors.filter(is_active=True, user__is_active=True).order_by("id")
        )
    specialties = sorted(
        {doctor.specialty for doctor in active_doctors if doctor.specialty}
    )
    return {
        "id": clinic.id,
        "name": clinic.name,
        "city": clinic.city,
        "address": clinic.address,
        "phone": clinic.phone,
        "contact_email": clinic.contact_email,
        "description": clinic.description,
        "specialties": specialties,
        "doctor_count": len(active_doctors),
        "is_active": clinic.is_active,
    }
