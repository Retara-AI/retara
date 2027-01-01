from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, RegexValidator
from django.db import models, transaction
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

FORCED_CHANGE_ROLES: frozenset[str] = frozenset(
    {
        RoleCode.CLINIC_ADMIN,
        RoleCode.DOCTOR,
        RoleCode.PHARMACY_USER,
    }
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

    @property
    def requires_password_change(self) -> bool:
        return bool(
            self.must_change_password
            and self.role_id
            and self.role.code in FORCED_CHANGE_ROLES
        )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.username = self.username.strip()
        self.email = self.email.strip().lower()
        self.full_name = self.full_name.strip()

        update_fields = kwargs.get("update_fields")
        should_sync_doctor = (
            self.pk is not None
            and (update_fields is None or "full_name" in update_fields)
            and bool(self.role_id)
            and self.role.code == RoleCode.DOCTOR
        )
        if not should_sync_doctor:
            super().save(*args, **kwargs)
            return

        with transaction.atomic():
            super().save(*args, **kwargs)
            Doctor.objects.filter(user_id=self.pk).exclude(
                full_name=self.full_name
            ).update(full_name=self.full_name, updated_at=timezone.now())
            cached_doctor = self._state.fields_cache.get("doctor_profile")
            if cached_doctor is not None:
                cached_doctor.full_name = self.full_name

    def __str__(self) -> str:
        return self.username


EMAIL_VERIFICATION_TOKEN_TTL = timedelta(hours=24)
PASSWORD_RESET_TOKEN_TTL = timedelta(hours=1)

# Consent text version shown by the analysis-consent dialog (CON-01).
# Bump when the consent wording changes so patients must re-consent.
ANALYSIS_CONSENT_VERSION = "1.0"


class ImageAnalysisConsent(models.Model):
    """Patient consent recorded before an eye image may be analysed (CON-01 / S2-12).

    Stores the consent-text version and the date it was granted so analysis can
    be blocked until a record exists, and so a version bump forces re-consent.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="analysis_consents",
    )
    version = models.CharField(max_length=16)
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "version"],
                name="imageanalysisconsent_user_version_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"Analysis consent {self.version} for {self.user_id}"


class ScreeningUpload(models.Model):
    """One stored eye-image upload awaiting analysis (IMG-01 / IMG-02, S2-17/S2-20).

    Bytes live in the agreed ai-services upload folder (RET-98 / IMG-06); this
    row records the owner, the image type the patient selected, and where the
    file is stored so it can be served back to its owner or an authorized
    doctor.
    """

    IMAGE_TYPE_FUNDUS = "fundus"
    IMAGE_TYPE_FRONT_EYE = "front_eye"
    IMAGE_TYPE_CHOICES = [
        (IMAGE_TYPE_FUNDUS, "Fundus image"),
        (IMAGE_TYPE_FRONT_EYE, "Front-eye photo"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="screening_uploads",
    )
    consent = models.ForeignKey(
        ImageAnalysisConsent,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploads",
    )
    image_type = models.CharField(max_length=20, choices=IMAGE_TYPE_CHOICES)
    eye_side = models.CharField(max_length=20, default="unknown")
    mime_type = models.CharField(max_length=40)
    file_size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "uploaded_at"]),
            models.Index(fields=["sha256"]),
        ]

    def __str__(self) -> str:
        return f"{self.image_type} upload {self.pk} by {self.user_id}"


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


def _validate_user_role(
    user: User | None,
    expected_role_code: str,
    field_name: str,
) -> None:
    """Reject profile/organization links whose user does not hold the required role."""
    if user is None:
        return
    if not user.role_id or user.role.code != expected_role_code:
        raise ValidationError(
            {
                field_name: f"User must have the '{expected_role_code}' role.",
            }
        )


class Clinic(models.Model):
    """Eye clinic organization administered by a single Clinic Administrator user."""

    admin_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="administered_clinic",
    )
    name = models.CharField(max_length=150, blank=True, default="")
    city = models.CharField(max_length=80, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    contact_email = models.EmailField(max_length=254, blank=True, default="")
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    profile_completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "clinic"
        ordering = ["id"]

    def clean(self) -> None:
        super().clean()
        if self.admin_user_id is not None:
            _validate_user_role(
                self.admin_user,
                RoleCode.CLINIC_ADMIN,
                "admin_user",
            )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.name = self.name.strip()
        self.city = self.city.strip()
        self.address = self.address.strip()
        self.phone = self.phone.strip()
        self.contact_email = self.contact_email.strip().lower()
        self.description = self.description.strip()
        if self.admin_user_id is not None:
            _validate_user_role(
                self.admin_user,
                RoleCode.CLINIC_ADMIN,
                "admin_user",
            )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name or f"Clinic #{self.pk}"


class Pharmacy(models.Model):
    """Pharmacy branch operated by a single Pharmacy User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pharmacy",
    )
    name = models.CharField(max_length=150, blank=True, default="")
    city = models.CharField(max_length=80, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    is_active = models.BooleanField(default=True)
    profile_completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pharmacy"
        ordering = ["id"]

    def clean(self) -> None:
        super().clean()
        if self.user_id is not None:
            _validate_user_role(self.user, RoleCode.PHARMACY_USER, "user")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.name = self.name.strip()
        self.city = self.city.strip()
        self.address = self.address.strip()
        self.phone = self.phone.strip()
        if self.user_id is not None:
            _validate_user_role(self.user, RoleCode.PHARMACY_USER, "user")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name or f"Pharmacy #{self.pk}"


class Patient(models.Model):
    class Gender(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        OTHER = "other", "Other"
        UNDISCLOSED = "undisclosed", "Undisclosed"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="patient_profile",
    )
    date_of_birth = models.DateField(
        null=True,
        blank=True,
        validators=[
            MaxValueValidator(timezone.localdate, "Date of birth cannot be in the future.")
        ],
    )
    gender = models.CharField(max_length=11, choices=Gender.choices, blank=True, default="")
    phone = models.CharField(
        max_length=30,
        blank=True,
        default="",
        validators=[
            RegexValidator(
                r"\A\+?(?:[() -]*[0-9]){7,15}\Z",
                "Enter 7 to 15 digits with optional spaces, parentheses, hyphens or leading +.",
            )
        ],
    )
    city = models.CharField(max_length=80, blank=True, default="")
    diabetes = models.BooleanField(null=True, blank=True, default=None)
    hypertension = models.BooleanField(null=True, blank=True, default=None)
    allergies = models.TextField(blank=True, default="")
    medications = models.TextField(blank=True, default="")
    health_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "patient"

    @property
    def age(self) -> int | None:
        born = self.date_of_birth
        if born is None:
            return None
        today = timezone.localdate()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    def clean(self) -> None:
        super().clean()
        if self.user_id is not None:
            _validate_user_role(self.user, RoleCode.PATIENT, "user")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.city = self.city.strip()
        self.phone = self.phone.strip()
        self.allergies = self.allergies.strip()
        self.medications = self.medications.strip()
        self.health_notes = self.health_notes.strip()
        self.clean()
        super().save(*args, **kwargs)


class Doctor(models.Model):
    """Doctor profile linked 1:1 to a Doctor user and belonging to a Clinic."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="doctor_profile",
    )
    clinic = models.ForeignKey(
        Clinic,
        on_delete=models.PROTECT,
        related_name="doctors",
    )
    full_name = models.CharField(max_length=150, blank=True, default="")
    specialty = models.CharField(max_length=100, blank=True, default="")
    city = models.CharField(max_length=80, blank=True, default="")
    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    license_number = models.CharField(max_length=60, blank=True, default="")
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    bio = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "doctor"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(consultation_fee__isnull=True)
                    | models.Q(consultation_fee__gte=0)
                ),
                name="doctor_consultation_fee_gte_0",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.user_id is not None:
            _validate_user_role(self.user, RoleCode.DOCTOR, "user")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_name = self.full_name.strip()
        self.specialty = self.specialty.strip()
        self.city = self.city.strip()
        self.license_number = self.license_number.strip()
        self.bio = self.bio.strip()

        if self.user_id is not None:
            _validate_user_role(self.user, RoleCode.DOCTOR, "user")

        update_fields = kwargs.get("update_fields")
        sync_name = self.user_id is not None and (
            update_fields is None or "full_name" in update_fields
        )
        if not sync_name:
            super().save(*args, **kwargs)
            return

        with transaction.atomic():
            # User.full_name is canonical; inherit it when omitted here and mirror
            # explicit Doctor name updates back to User atomically to prevent drift.
            if not self.full_name and self.user.full_name:
                self.full_name = self.user.full_name.strip()
            elif self.full_name != self.user.full_name:
                User.objects.filter(pk=self.user_id).update(
                    full_name=self.full_name,
                    updated_at=timezone.now(),
                )
                self.user.full_name = self.full_name
            super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.full_name or f"Doctor #{self.pk}"


class AuditLog(models.Model):
    """Immutable audit trail for critical account and platform actions."""

    class Action(models.TextChoices):
        ACCOUNT_CREATED = "account_created", "Account created"
        PASSWORD_CHANGED = "password_changed", "Password changed"

    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=60)
    entity_id = models.BigIntegerField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_log"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"], name="auditlog_entity_idx"),
            models.Index(
                fields=["actor_user", "created_at"],
                name="auditlog_actor_created_idx",
            ),
            models.Index(
                fields=["action", "created_at"],
                name="auditlog_action_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.action} on {self.entity_type}#{self.entity_id}"


class AvailabilitySlot(models.Model):
    """Bookable availability window offered by a doctor (ERD: AVAILABILITY_SLOT)."""

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    slot_start = models.DateTimeField()
    slot_end = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "availability_slot"
        ordering = ["slot_start", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(slot_end__gt=models.F("slot_start")),
                name="availabilityslot_end_gt_start",
            ),
        ]
        indexes = [
            models.Index(
                fields=["doctor", "slot_start"],
                name="avail_doctor_start_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if (
            self.slot_start is not None
            and self.slot_end is not None
            and self.slot_end <= self.slot_start
        ):
            raise ValidationError(
                {"slot_end": "Slot end time must be after slot start time."}
            )

    def __str__(self) -> str:
        return f"Doctor #{self.doctor_id}: {self.slot_start} - {self.slot_end}"
