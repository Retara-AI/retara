from __future__ import annotations

import hashlib
import math
import re
import secrets
import string
import uuid
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable

from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.http import FileResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .authentication import EnforceCsrfOnlyAuthentication
from .exceptions import RetaraAPIError
from .models import (
    ANALYSIS_CONSENT_VERSION,
    EMAIL_VERIFICATION_TOKEN_TTL,
    PASSWORD_RESET_TOKEN_TTL,
    AuditLog,
    AvailabilitySlot,
    Clinic,
    ConsentRecord,
    Doctor,
    EmailToken,
    ImageAnalysisConsent,
    Patient,
    Pharmacy,
    RoleCode,
    ScreeningUpload,
    User,
)
from .permissions import (
    ROLE_LABELS,
    ROLE_SUMMARY,
    WORKSPACES_BY_SLUG,
    IsClinicAdmin,
    IsDoctor,
    IsPatient,
    IsPharmacyUser,
    IsSuperAdmin,
    PasswordChangeCompleted,
)
from .serializers import (
    AvailabilitySlotInputSerializer,
    ChangePasswordSerializer,
    ClinicDoctorCreateSerializer,
    DoctorProfileUpdateSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PatientHealthInfoSerializer,
    PatientProfileSerializer,
    RegisterSerializer,
    ResendVerificationEmailSerializer,
    SuperAdminAccountCreateSerializer,
    serialize_availability_slot,
    serialize_clinic_doctor,
    serialize_doctor_profile,
    serialize_public_clinic,
    serialize_public_doctor,
    serialize_user,
)

MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)

# Precomputed once so unknown-username lookups run a real password-hasher check
# and do not leak account existence via response timing.
DUMMY_PASSWORD_HASH = make_password("RetaraDummyTimingSecret!2026")

INVALID_CREDENTIALS_BODY = {
    "code": "invalid_credentials",
    "message": "Invalid username, email, or password.",
}


def _locked_response(locked_until) -> Response:
    remaining = max(1, math.ceil((locked_until - timezone.now()).total_seconds()))
    return Response(
        {
            "code": "account_locked",
            "message": (
                "Too many failed sign-in attempts. "
                "Your account is temporarily locked."
            ),
            "retry_after_seconds": remaining,
        },
        status=status.HTTP_423_LOCKED,
    )


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response({"status": "ok", "service": "retara-backend"})


class CsrfCookieView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    allow_pending_password_change = True

    @method_decorator(ensure_csrf_cookie)
    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordPolicyView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    allow_pending_password_change = True

    def get(self, request: Request) -> Response:
        return Response(
            {"min_length": settings.PASSWORD_MIN_LENGTH},
            status=status.HTTP_200_OK,
        )


class LoginView(APIView):
    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        identifier: str = serializer.validated_data["identifier"]
        password: str = serializer.validated_data["password"]

        user = User.objects.filter(
            Q(username=identifier) | Q(email__iexact=identifier)
        ).first()

        if user is None:
            check_password(password, DUMMY_PASSWORD_HASH)
            return Response(INVALID_CREDENTIALS_BODY, status=status.HTTP_401_UNAUTHORIZED)

        now = timezone.now()
        if user.locked_until is not None:
            if user.locked_until > now:
                return _locked_response(user.locked_until)
            user.failed_login_attempts = 0
            user.locked_until = None
            user.save(
                update_fields=["failed_login_attempts", "locked_until", "updated_at"]
            )

        if not user.check_password(password):
            with transaction.atomic():
                locked_user = User.objects.select_for_update(of=("self",)).get(
                    pk=user.pk
                )
                now = timezone.now()
                if locked_user.locked_until is not None:
                    if locked_user.locked_until > now:
                        return _locked_response(locked_user.locked_until)
                    locked_user.failed_login_attempts = 0
                    locked_user.locked_until = None

                locked_user.failed_login_attempts += 1
                if locked_user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
                    locked_user.locked_until = now + LOCKOUT_DURATION
                    locked_user.save(
                        update_fields=[
                            "failed_login_attempts",
                            "locked_until",
                            "updated_at",
                        ]
                    )
                    return _locked_response(locked_user.locked_until)

                locked_user.save(
                    update_fields=["failed_login_attempts", "locked_until", "updated_at"]
                )
            return Response(INVALID_CREDENTIALS_BODY, status=status.HTTP_401_UNAUTHORIZED)

        if (
            user.role.code == RoleCode.PATIENT
            and not user.is_email_verified
        ):
            return Response(
                {
                    "code": "email_not_verified",
                    "message": (
                        "Verify your email address before signing in. "
                        "Check your inbox for the verification link."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not user.is_active:
            return Response(
                {
                    "code": "account_disabled",
                    "message": (
                        "This account has been disabled. "
                        "Contact your clinic administrator or support."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.failed_login_attempts != 0 or user.locked_until is not None:
            user.failed_login_attempts = 0
            user.locked_until = None
            user.save(
                update_fields=["failed_login_attempts", "locked_until", "updated_at"]
            )

        auth_login(
            request._request,
            user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        return Response({"user": serialize_user(user)}, status=status.HTTP_200_OK)


class LogoutView(APIView):
    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    allow_pending_password_change = True

    def post(self, request: Request) -> Response:
        auth_logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted]
    allow_pending_password_change = True

    def get(self, request: Request) -> Response:
        return Response({"user": serialize_user(request.user)}, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    """Forces first-login temporary password replacement for eligible roles."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted]
    allow_pending_password_change = True
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_change_password"

    def post(self, request: Request) -> Response:
        if not request.user.requires_password_change:
            return Response(
                {
                    "code": "password_change_not_required",
                    "message": "A password change is not required for this account.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ChangePasswordSerializer(data=request.data)
        if not serializer.is_valid():
            errors: dict[str, list[str]] = {}
            first_message = "Please review the highlighted fields and try again."
            for field, msgs in serializer.errors.items():
                field_msgs = [str(m) for m in (msgs if isinstance(msgs, list) else [msgs])]
                errors[str(field)] = field_msgs
                if field_msgs and first_message == "Please review the highlighted fields and try again.":
                    first_message = field_msgs[0]
            return Response(
                {
                    "code": "validation_error",
                    "message": first_message,
                    "errors": errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        current_password: str = serializer.validated_data["current_password"]
        new_password: str = serializer.validated_data["new_password"]

        if not request.user.check_password(current_password):
            msg = "Your temporary password is incorrect."
            return Response(
                {
                    "code": "validation_error",
                    "message": msg,
                    "errors": {"current_password": [msg]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_password_errors: list[str] = []
        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as exc:
            new_password_errors.extend(str(m) for m in exc.messages)

        if new_password == current_password or request.user.check_password(new_password):
            diff_msg = "Your new password must differ from your temporary password."
            if diff_msg not in new_password_errors:
                new_password_errors.append(diff_msg)

        if new_password_errors:
            return Response(
                {
                    "code": "validation_error",
                    "message": new_password_errors[0],
                    "errors": {"new_password": new_password_errors},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            locked_user = User.objects.select_for_update(of=("self",)).get(
                pk=request.user.pk
            )
            if not locked_user.requires_password_change:
                return Response(
                    {
                        "code": "password_change_not_required",
                        "message": "A password change is not required for this account.",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            locked_user.set_password(new_password)
            locked_user.must_change_password = False
            locked_user.failed_login_attempts = 0
            locked_user.locked_until = None
            locked_user.save(
                update_fields=[
                    "password",
                    "must_change_password",
                    "failed_login_attempts",
                    "locked_until",
                    "updated_at",
                ]
            )
            AuditLog.objects.create(
                actor_user=locked_user,
                action=AuditLog.Action.PASSWORD_CHANGED,
                entity_type="user",
                entity_id=locked_user.id,
                ip_address=_client_ip(request),
                changes={"reason": "first_login"},
            )

        request._request.user = locked_user
        update_session_auth_hash(request._request, locked_user)
        return Response(
            {"user": serialize_user(locked_user)},
            status=status.HTTP_200_OK,
        )


def _unique_username(email: str) -> str:
    local_part = email.split("@", 1)[0].strip().lower()
    base = "".join(
        character
        for character in local_part
        if character.isalnum() or character in "._-"
    )
    base = (base or "patient")[:140]

    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix += 1
        candidate = f"{base}{suffix}"
    return candidate


class RegisterView(APIView):
    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=_unique_username(data["email"]),
                    email=data["email"],
                    password=data["password"],
                    full_name=data["full_name"],
                    role_code=RoleCode.PATIENT,
                    is_active=True,
                    is_email_verified=False,
                )
                ConsentRecord.objects.create(
                    user=user,
                    terms_accepted=True,
                    privacy_accepted=True,
                )
                token = EmailToken.issue(user)
        except IntegrityError as exc:
            raise RetaraAPIError(
                "email_taken",
                "An account with this email already exists.",
            ) from exc

        verification_url = (
            f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={token.token}"
        )
        send_mail(
            "Verify your Retara account",
            (
                f"Hi {data['full_name']},\n\n"
                "Welcome to Retara. Verify your email address to activate your "
                "account:\n"
                f"{verification_url}\n\n"
                "This link expires in 24 hours. If you did not create this "
                "account, you can ignore this email."
            ),
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )

        return Response(
            {
                "code": "verification_sent",
                "message": (
                    "Account created. Check your email for the verification link."
                ),
                "email": user.email,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        token_value = request.query_params.get("token", "").strip()
        if not token_value:
            raise RetaraAPIError(
                "invalid_token",
                "This verification link is invalid.",
            )

        token = (
            EmailToken.objects.select_related("user")
            .filter(token=token_value, purpose=EmailToken.Purpose.VERIFY)
            .first()
        )
        if token is None:
            raise RetaraAPIError(
                "invalid_token",
                "This verification link is invalid.",
            )
        if token.used_at is not None:
            raise RetaraAPIError(
                "token_used",
                "This verification link has already been used. You can sign in.",
            )
        if not token.is_valid:
            raise RetaraAPIError(
                "expired_token",
                (
                    "This verification link has expired. Create a new account or "
                    "contact support for help."
                ),
            )

        with transaction.atomic():
            token.used_at = timezone.now()
            token.save(update_fields=["used_at"])
            user = token.user
            user.is_email_verified = True
            user.is_active = True
            user.save(
                update_fields=["is_email_verified", "is_active", "updated_at"]
            )

        return Response(
            {
                "code": "email_verified",
                "message": "Your email is verified. You can now sign in.",
            },
            status=status.HTTP_200_OK,
        )


# Identical for unknown, already-verified, and unverified addresses so the
# endpoint cannot be used to enumerate accounts.
RESEND_VERIFICATION_MESSAGE = (
    "If an unverified account exists for that email, a new verification link "
    "is on its way. Check your inbox — the link expires in 24 hours."
)


class ResendVerificationEmailView(APIView):
    """Invalidates unused verify links and emails a fresh 24-hour link."""

    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_resend_verification"

    def post(self, request: Request) -> Response:
        serializer = ResendVerificationEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.filter(email__iexact=email).first()
        if user is not None and not user.is_email_verified:
            try:
                with transaction.atomic():
                    # Delete unused verify tokens instead of setting used_at so
                    # old links return invalid_token rather than token_used
                    # (which VerifyEmailStatus treats as already verified).
                    EmailToken.objects.filter(
                        user=user,
                        purpose=EmailToken.Purpose.VERIFY,
                        used_at__isnull=True,
                    ).delete()
                    token = EmailToken.issue(
                        user,
                        purpose=EmailToken.Purpose.VERIFY,
                        ttl=EMAIL_VERIFICATION_TOKEN_TTL,
                    )
                    verification_url = (
                        f"{settings.FRONTEND_URL.rstrip('/')}"
                        f"/verify-email?token={token.token}"
                    )
                    greeting = user.full_name or user.username
                    try:
                        send_mail(
                            "Verify your Retara account",
                            (
                                f"Hi {greeting},\n\n"
                                "Here is your new link to verify your Retara "
                                "email address:\n"
                                f"{verification_url}\n\n"
                                "This link expires in 24 hours and replaces any "
                                "previous verification link. If you did not "
                                "request it, you can ignore this email."
                            ),
                            settings.DEFAULT_FROM_EMAIL,
                            [user.email],
                            fail_silently=False,
                        )
                    except Exception as exc:
                        raise _EmailDeliveryError() from exc
            except _EmailDeliveryError as exc:
                raise RetaraAPIError(
                    "email_delivery_failed",
                    "Could not deliver verification email. Please try again later.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                ) from exc

        return Response(
            {
                "code": "verification_sent",
                "message": RESEND_VERIFICATION_MESSAGE,
            },
            status=status.HTTP_200_OK,
        )


# Identical for known and unknown addresses so the endpoint cannot be used to
# discover which emails are registered.
PASSWORD_RESET_MESSAGE = (
    "If an account exists for that email, a password reset link is on its way. "
    "Check your inbox — the link expires in 1 hour."
)


class PasswordResetRequestView(APIView):
    """Emails a single-use reset link. Never reveals whether the account exists."""

    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        token: EmailToken | None = None
        recipient_email = ""
        recipient_username = ""

        user_id = (
            User.objects.filter(email__iexact=email).values_list("pk", flat=True).first()
        )
        if user_id is not None:
            # Lock the User row first (consistent lock order with confirm, login,
            # and change-password) so concurrent reset requests serialize and
            # leave only the newest unused token for this account.
            with transaction.atomic():
                locked_user = (
                    User.objects.select_for_update(of=("self",))
                    .filter(pk=user_id)
                    .first()
                )
                if locked_user is not None:
                    EmailToken.objects.filter(
                        user=locked_user,
                        purpose=EmailToken.Purpose.PASSWORD_RESET,
                        used_at__isnull=True,
                    ).delete()
                    token = EmailToken.issue(
                        locked_user,
                        purpose=EmailToken.Purpose.PASSWORD_RESET,
                        ttl=PASSWORD_RESET_TOKEN_TTL,
                    )
                    recipient_email = locked_user.email
                    recipient_username = locked_user.username

        if token is not None:
            reset_url = (
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/reset-password?token={token.token}"
            )
            send_mail(
                "Reset your Retara password",
                (
                    f"Hi {recipient_username},\n\n"
                    "Use this link to choose a new password:\n"
                    f"{reset_url}\n\n"
                    "This link expires in 1 hour and can only be used once. If "
                    "you did not request it, ignore this email — your password "
                    "will not change."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [recipient_email],
                fail_silently=False,
            )

        return Response(
            {"code": "reset_requested", "message": PASSWORD_RESET_MESSAGE},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """Consumes the emailed token and stores the new password."""

    authentication_classes = [EnforceCsrfOnlyAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        token_ref = (
            EmailToken.objects.filter(
                token=data["token"],
                purpose=EmailToken.Purpose.PASSWORD_RESET,
            )
            .values("pk", "user_id")
            .first()
        )
        if token_ref is None:
            raise RetaraAPIError(
                "invalid_token",
                "This password reset link is invalid.",
            )

        # Lock User first, then EmailToken (matching PasswordResetRequestView's
        # lock order) to prevent deadlocks and ensure only one concurrent request
        # can consume a token or update the user's password and flags.
        with transaction.atomic():
            locked_user = (
                User.objects.select_for_update(of=("self",))
                .filter(pk=token_ref["user_id"])
                .first()
            )
            if locked_user is None:
                raise RetaraAPIError(
                    "invalid_token",
                    "This password reset link is invalid.",
                )

            token = (
                EmailToken.objects.select_for_update()
                .filter(
                    pk=token_ref["pk"],
                    user_id=locked_user.pk,
                    purpose=EmailToken.Purpose.PASSWORD_RESET,
                )
                .first()
            )
            if token is None:
                raise RetaraAPIError(
                    "invalid_token",
                    "This password reset link is invalid.",
                )
            if token.used_at is not None:
                raise RetaraAPIError(
                    "token_used",
                    "This password reset link has already been used. Request a new one.",
                )
            if not token.is_valid:
                raise RetaraAPIError(
                    "expired_token",
                    "This password reset link has expired. Request a new one.",
                )

            token.used_at = timezone.now()
            token.save(update_fields=["used_at"])
            locked_user.set_password(data["password"])
            # A reset satisfies forced first-login password change (AUTH-11)
            # and clears login lockout state.
            locked_user.must_change_password = False
            locked_user.failed_login_attempts = 0
            locked_user.locked_until = None
            locked_user.save(
                update_fields=[
                    "password",
                    "must_change_password",
                    "failed_login_attempts",
                    "locked_until",
                    "updated_at",
                ]
            )

        return Response(
            {
                "code": "password_reset",
                "message": "Your password has been changed. You can now sign in.",
            },
            status=status.HTTP_200_OK,
        )


def _live_summary_value(key: str) -> str:
    """Real counts for the summary cards whose backing data exists in Sprint 1."""
    if key == "active_users":
        return str(User.objects.filter(is_active=True).count())
    raise KeyError(f"No live summary query is registered for {key!r}.")


def build_summary(role_code: str) -> list[dict[str, Any]]:
    """Build the dashboard summary cards for a role.

    Cards marked "live" are queried from the database; cards marked "planned"
    return value=None so the UI can show "Coming soon" instead of a fake 0.
    """
    cards: list[dict[str, Any]] = []
    for spec in ROLE_SUMMARY.get(role_code, []):
        status_kind = spec["status"]
        cards.append(
            {
                "key": spec["key"],
                "label": spec["label"],
                "value": _live_summary_value(spec["key"]) if status_kind == "live" else None,
                "caption": spec["caption"],
                "status": status_kind,
            }
        )
    return cards


class BaseWorkspaceView(APIView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted]
    workspace_slug = ""

    def get(self, request: Request) -> Response:
        workspace = WORKSPACES_BY_SLUG[self.workspace_slug]
        return Response(
            {
                "workspace": {
                    **workspace,
                    "summary": build_summary(workspace["role"]),
                }
            },
            status=status.HTTP_200_OK,
        )


class PatientWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]
    workspace_slug = "patient"


class DoctorWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsDoctor]
    workspace_slug = "doctor"


class ClinicAdminWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsClinicAdmin]
    workspace_slug = "clinic-admin"


class PharmacyWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPharmacyUser]
    workspace_slug = "pharmacy"


class SuperAdminWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsSuperAdmin]
    workspace_slug = "super-admin"


INITIAL_PASSWORD_SYMBOLS = "!@#$%^&*-_"
INITIAL_PASSWORD_ALPHABET = (
    string.ascii_uppercase
    + string.ascii_lowercase
    + string.digits
    + INITIAL_PASSWORD_SYMBOLS
)


class _EmailDeliveryError(Exception):
    """Signals credential-email dispatch failure so transaction.atomic rolls back."""


def _generate_initial_password(length: int = 16) -> str:
    """Generate a temporary password that satisfies check_password_strength."""
    rng = secrets.SystemRandom()
    chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(INITIAL_PASSWORD_SYMBOLS),
    ]
    chars.extend(
        secrets.choice(INITIAL_PASSWORD_ALPHABET)
        for _ in range(max(0, length - len(chars)))
    )
    rng.shuffle(chars)
    return "".join(chars)


def _create_organization_for_role(
    user: User,
    role_code: str,
    org_name: str,
) -> tuple[str, Clinic | Pharmacy]:
    if role_code == RoleCode.CLINIC_ADMIN:
        return "clinic", Clinic.objects.create(admin_user=user, name=org_name)
    if role_code == RoleCode.PHARMACY_USER:
        return "pharmacy", Pharmacy.objects.create(user=user, name=org_name)
    raise ValueError(f"Unsupported organization role: {role_code}")


def _client_ip(request: Request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        candidate = forwarded.split(",", 1)[0].strip()
        if candidate:
            return candidate
    remote = request.META.get("REMOTE_ADDR", "").strip()
    return remote or None


class SuperAdminAccountCreateView(APIView):
    """Creates clinic or pharmacy organization accounts and emails initial credentials."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsSuperAdmin]

    def post(self, request: Request) -> Response:
        serializer = SuperAdminAccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        role_code: str = data["role"]
        initial_password = _generate_initial_password()
        role_label = ROLE_LABELS[role_code]
        login_url = f"{settings.FRONTEND_URL.rstrip('/')}/login"

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data["username"],
                    email=data["email"],
                    password=initial_password,
                    full_name=data["full_name"],
                    role_code=role_code,
                    created_by=request.user,
                    is_active=True,
                    is_email_verified=True,
                    must_change_password=True,
                )
                org_type, organization = _create_organization_for_role(
                    user,
                    role_code,
                    data["name"],
                )
                AuditLog.objects.create(
                    actor_user=request.user,
                    action=AuditLog.Action.ACCOUNT_CREATED,
                    entity_type="user",
                    entity_id=user.id,
                    ip_address=_client_ip(request),
                    changes={
                        "username": user.username,
                        "email": user.email,
                        "role": role_code,
                        "organization_type": org_type,
                        "organization_id": organization.id,
                        "organization_name": organization.name,
                        "must_change_password": user.must_change_password,
                    },
                )

                greeting = user.full_name or user.username
                try:
                    send_mail(
                        "Your Retara organization account credentials",
                        (
                            f"Hi {greeting},\n\n"
                            f"A {role_label} account has been created for you on Retara.\n\n"
                            f"Sign in at: {login_url}\n"
                            f"Username: {user.username}\n"
                            f"Email: {user.email}\n"
                            f"Temporary password: {initial_password}\n\n"
                            "For your security, you will be required to change this "
                            "password when you sign in for the first time."
                        ),
                        settings.DEFAULT_FROM_EMAIL,
                        [user.email],
                        fail_silently=False,
                    )
                except Exception as exc:
                    raise _EmailDeliveryError() from exc
        except IntegrityError as exc:
            if User.objects.filter(email__iexact=data["email"]).exists():
                raise RetaraAPIError(
                    "email_taken",
                    "An account with this email already exists.",
                ) from exc
            raise RetaraAPIError(
                "username_taken",
                "An account with this username already exists.",
            ) from exc
        except _EmailDeliveryError as exc:
            raise RetaraAPIError(
                "email_delivery_failed",
                "Could not deliver initial credentials email. No account was created.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        return Response(
            {
                "code": "account_created",
                "message": "Account created and initial credentials emailed.",
                "user": serialize_user(user),
                "organization": {
                    "type": org_type,
                    "id": organization.id,
                    "name": organization.name,
                    "is_active": organization.is_active,
                },
            },
            status=status.HTTP_201_CREATED,
        )


def _parse_clinic_id(supplied: Any) -> int:
    """Strictly parse an integer clinic ID without boolean or float truncation."""
    if isinstance(supplied, bool):
        raise PermissionDenied()
    if isinstance(supplied, int):
        return supplied
    if isinstance(supplied, str):
        stripped = supplied.strip()
        if re.fullmatch(r"-?\d+", stripped):
            return int(stripped)
    raise PermissionDenied()


def _reject_mismatched_clinic_override(request_data: Any, own_clinic_id: int) -> None:
    """Reject attempts to target another clinic via client-supplied clinic fields."""
    if not isinstance(request_data, Mapping):
        return
    for key in ("clinic_id", "clinic"):
        if key not in request_data:
            continue
        supplied = request_data.get(key)
        if supplied is None or supplied == "":
            continue
        if _parse_clinic_id(supplied) != own_clinic_id:
            raise PermissionDenied()


def _resolve_active_clinic(user: User) -> Clinic:
    clinic = Clinic.objects.filter(admin_user=user).first()
    if clinic is None:
        raise RetaraAPIError(
            "clinic_not_found",
            "No clinic is linked to this administrator account.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not clinic.is_active:
        raise PermissionDenied()
    return clinic


class ClinicDoctorCreateView(APIView):
    """Allows a Clinic Administrator to list and create doctor accounts in their own clinic."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsClinicAdmin]

    def get(self, request: Request) -> Response:
        clinic = _resolve_active_clinic(request.user)
        _reject_mismatched_clinic_override(request.query_params, clinic.id)

        base_queryset = (
            Doctor.objects.select_related("user", "clinic")
            .prefetch_related("availability_slots")
            .filter(clinic=clinic)
            .order_by("id")
        )

        agg = base_queryset.aggregate(
            total_doctors=Count("id"),
            active_accounts=Count(
                "id",
                filter=Q(is_active=True, user__is_active=True),
            ),
            pending_password_change=Count(
                "id",
                filter=Q(
                    is_active=True,
                    user__is_active=True,
                    user__must_change_password=True,
                ),
            ),
        )
        total_doctors = agg["total_doctors"]
        active_accounts = agg["active_accounts"]
        pending_password_change = agg["pending_password_change"]
        inactive_accounts = total_doctors - active_accounts
        specialties = sorted(
            {
                value.strip()
                for value in base_queryset.exclude(specialty="").values_list(
                    "specialty", flat=True
                )
                if value and value.strip()
            },
            key=str.lower,
        )

        queryset = base_queryset
        query = request.query_params.get("q", "").strip()
        specialty = request.query_params.get("specialty", "").strip()
        account_status = request.query_params.get("status", "").strip().lower()

        if query:
            queryset = queryset.filter(
                Q(full_name__icontains=query)
                | Q(specialty__icontains=query)
                | Q(user__email__icontains=query)
                | Q(user__username__icontains=query)
            )
        if specialty:
            queryset = queryset.filter(specialty__iexact=specialty)
        if account_status == "active":
            queryset = queryset.filter(
                is_active=True,
                user__is_active=True,
                user__must_change_password=False,
            )
        elif account_status == "pending_password_change":
            queryset = queryset.filter(
                is_active=True,
                user__is_active=True,
                user__must_change_password=True,
            )
        elif account_status == "inactive":
            queryset = queryset.filter(
                Q(is_active=False) | Q(user__is_active=False)
            )

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        items = [serialize_clinic_doctor(doc) for doc in page]
        response = paginator.get_paginated_response(items)
        response.data = {
            "clinic": {
                "id": clinic.id,
                "name": clinic.name,
                "city": clinic.city,
                "is_active": clinic.is_active,
            },
            "summary": {
                "total_doctors": total_doctors,
                "active_accounts": active_accounts,
                "pending_password_change": pending_password_change,
                "inactive_accounts": inactive_accounts,
                "specialties_count": len(specialties),
                "specialties": specialties,
            },
            **response.data,
        }
        return response

    def post(self, request: Request) -> Response:
        clinic = _resolve_active_clinic(request.user)

        _reject_mismatched_clinic_override(request.data, clinic.id)

        serializer = ClinicDoctorCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        initial_password = _generate_initial_password()
        login_url = f"{settings.FRONTEND_URL.rstrip('/')}/login"

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data["username"],
                    email=data["email"],
                    password=initial_password,
                    full_name=data["full_name"],
                    role_code=RoleCode.DOCTOR,
                    created_by=request.user,
                    is_active=True,
                    is_email_verified=True,
                    must_change_password=True,
                )
                doctor_fields: dict[str, Any] = {
                    "user": user,
                    "clinic": clinic,
                    "full_name": user.full_name,
                    "is_active": True,
                }
                for field_name in (
                    "specialty",
                    "city",
                    "consultation_fee",
                    "license_number",
                    "experience_years",
                    "bio",
                ):
                    if field_name in data:
                        doctor_fields[field_name] = data[field_name]
                doctor = Doctor.objects.create(**doctor_fields)

                AuditLog.objects.create(
                    actor_user=request.user,
                    action=AuditLog.Action.ACCOUNT_CREATED,
                    entity_type="user",
                    entity_id=user.id,
                    ip_address=_client_ip(request),
                    changes={
                        "username": user.username,
                        "email": user.email,
                        "role": RoleCode.DOCTOR,
                        "organization_type": "clinic",
                        "organization_id": clinic.id,
                        "organization_name": clinic.name,
                        "doctor_id": doctor.id,
                        "must_change_password": user.must_change_password,
                    },
                )

                greeting = user.full_name or user.username
                clinic_label = clinic.name or "your clinic"
                try:
                    send_mail(
                        "Your Retara doctor account credentials",
                        (
                            f"Hi {greeting},\n\n"
                            f"A Doctor account has been created for you at {clinic_label} on Retara.\n\n"
                            f"Sign in at: {login_url}\n"
                            f"Username: {user.username}\n"
                            f"Email: {user.email}\n"
                            f"Temporary password: {initial_password}\n\n"
                            "For your security, you will be required to change this "
                            "password when you sign in for the first time."
                        ),
                        settings.DEFAULT_FROM_EMAIL,
                        [user.email],
                        fail_silently=False,
                    )
                except Exception as exc:
                    raise _EmailDeliveryError() from exc
        except IntegrityError as exc:
            if User.objects.filter(email__iexact=data["email"]).exists():
                raise RetaraAPIError(
                    "email_taken",
                    "An account with this email already exists.",
                ) from exc
            raise RetaraAPIError(
                "username_taken",
                "An account with this username already exists.",
            ) from exc
        except _EmailDeliveryError as exc:
            raise RetaraAPIError(
                "email_delivery_failed",
                "Could not deliver initial credentials email. No account was created.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        created_doctor = (
            Doctor.objects.select_related("user", "clinic")
            .prefetch_related("availability_slots")
            .get(pk=doctor.pk)
        )
        return Response(
            {
                "code": "account_created",
                "message": "Doctor account created and initial credentials emailed.",
                "user": serialize_user(user),
                "doctor": serialize_doctor_profile(created_doctor),
            },
            status=status.HTTP_201_CREATED,
        )


def _resolve_doctor_profile(user: User) -> Doctor:
    doctor = (
        Doctor.objects.select_related("user", "clinic")
        .prefetch_related("availability_slots")
        .filter(user=user)
        .first()
    )
    if doctor is not None:
        return doctor

    if user.created_by_id is not None:
        clinic = Clinic.objects.filter(admin_user_id=user.created_by_id).first()
        if clinic is not None:
            doctor = Doctor.objects.create(
                user=user,
                clinic=clinic,
                full_name=user.full_name,
            )
            return (
                Doctor.objects.select_related("user", "clinic")
                .prefetch_related("availability_slots")
                .get(pk=doctor.pk)
            )

    raise RetaraAPIError(
        "doctor_profile_not_found",
        "No doctor profile is linked to this account yet. Contact your clinic administrator.",
        status_code=status.HTTP_404_NOT_FOUND,
    )


class PatientMeProfileView(APIView):
    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]

    def get(self, request: Request) -> Response:
        profile = getattr(request.user, "patient_profile", None) or Patient(user=request.user)
        return Response({"patient": PatientProfileSerializer(profile).data})

    def patch(self, request: Request) -> Response:
        serializer = PatientProfileSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        name = data.pop("user", None)
        with transaction.atomic():
            # Serialize first writes even when the profile row does not exist yet.
            user = User.objects.select_for_update(of=("self",)).get(pk=request.user.pk)
            if user.role.code != RoleCode.PATIENT or not user.is_active:
                raise PermissionDenied()
            if name:
                user.full_name = name["full_name"]
                user.save(update_fields=["full_name", "updated_at"])
            profile, _ = Patient.objects.update_or_create(user=user, defaults=data)
            return Response({"patient": PatientProfileSerializer(profile).data})

    def put(self, request: Request) -> Response:
        return self.patch(request)


class DoctorPatientHealthInfoView(APIView):
    """Read-only patient health information restricted to authorized doctors."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsDoctor]

    def get(self, request: Request, patient_id: int) -> Response:
        patient = (
            Patient.objects.select_related("user")
            .filter(pk=patient_id, user__is_active=True)
            .first()
        )
        if patient is None:
            raise RetaraAPIError(
                "patient_not_found",
                "Patient record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {"health_info": PatientHealthInfoSerializer(patient).data},
            status=status.HTTP_200_OK,
        )


class DoctorMeProfileView(APIView):
    """Allows an authenticated doctor to view and update their own profile."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsDoctor]

    def get(self, request: Request) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        return Response(
            {"doctor": serialize_doctor_profile(doctor)},
            status=status.HTTP_200_OK,
        )

    def patch(self, request: Request) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        existing_slots = {
            (slot.slot_start, slot.slot_end)
            for slot in doctor.availability_slots.all()
        }
        serializer = DoctorProfileUpdateSerializer(
            data=request.data,
            partial=True,
            context={"existing_slots": existing_slots},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        availability_slots = data.pop("availability", None)

        with transaction.atomic():
            for field_name in (
                "full_name",
                "specialty",
                "city",
                "consultation_fee",
                "license_number",
                "experience_years",
                "bio",
            ):
                if field_name in data:
                    setattr(doctor, field_name, data[field_name])

            doctor.save()

            if availability_slots is not None:
                doctor.availability_slots.all().delete()
                if availability_slots:
                    AvailabilitySlot.objects.bulk_create(
                        [
                            AvailabilitySlot(
                                doctor=doctor,
                                slot_start=slot["slot_start"],
                                slot_end=slot["slot_end"],
                            )
                            for slot in availability_slots
                        ]
                    )

        refreshed = (
            Doctor.objects.select_related("user", "clinic")
            .prefetch_related("availability_slots")
            .get(pk=doctor.pk)
        )
        return Response(
            {"doctor": serialize_doctor_profile(refreshed)},
            status=status.HTTP_200_OK,
        )

    def put(self, request: Request) -> Response:
        return self.patch(request)


def _ensure_no_slot_overlap(
    doctor: Doctor,
    slot_start: Any,
    slot_end: Any,
    *,
    exclude_slot_id: int | None = None,
) -> None:
    qs = AvailabilitySlot.objects.filter(
        doctor=doctor,
        slot_start__lt=slot_end,
        slot_end__gt=slot_start,
    )
    if exclude_slot_id is not None:
        qs = qs.exclude(pk=exclude_slot_id)
    if qs.exists():
        raise RetaraAPIError(
            "overlapping_availability",
            "Availability slots cannot overlap.",
        )


class DoctorMeSlotListCreateView(APIView):
    """List or add availability slots for the authenticated doctor."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsDoctor]

    def get(self, request: Request) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        slots = doctor.availability_slots.order_by("slot_start", "id")
        return Response(
            {"slots": [serialize_availability_slot(slot) for slot in slots]},
            status=status.HTTP_200_OK,
        )

    def post(self, request: Request) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        serializer = AvailabilitySlotInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            locked_doctor = Doctor.objects.select_for_update().get(pk=doctor.pk)
            _ensure_no_slot_overlap(
                locked_doctor, data["slot_start"], data["slot_end"]
            )
            slot = AvailabilitySlot.objects.create(
                doctor=locked_doctor,
                slot_start=data["slot_start"],
                slot_end=data["slot_end"],
            )

        return Response(
            {"slot": serialize_availability_slot(slot)},
            status=status.HTTP_201_CREATED,
        )


class DoctorMeSlotDetailView(APIView):
    """Edit or remove a single availability slot owned by the authenticated doctor."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsDoctor]

    def _update_slot(
        self, request: Request, slot_id: int, *, partial: bool
    ) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        with transaction.atomic():
            locked_doctor = Doctor.objects.select_for_update().get(pk=doctor.pk)
            slot = AvailabilitySlot.objects.filter(
                pk=slot_id, doctor=locked_doctor
            ).first()
            if slot is None:
                raise RetaraAPIError(
                    "slot_not_found",
                    "Availability slot not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            serializer = AvailabilitySlotInputSerializer(
                data=request.data,
                partial=partial,
                context={"existing_slot": slot},
            )
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            new_start = data.get("slot_start", slot.slot_start)
            new_end = data.get("slot_end", slot.slot_end)

            _ensure_no_slot_overlap(
                locked_doctor,
                new_start,
                new_end,
                exclude_slot_id=slot.pk,
            )
            slot.slot_start = new_start
            slot.slot_end = new_end
            slot.save(update_fields=["slot_start", "slot_end"])

        return Response(
            {"slot": serialize_availability_slot(slot)},
            status=status.HTTP_200_OK,
        )

    def patch(self, request: Request, slot_id: int) -> Response:
        return self._update_slot(request, slot_id, partial=True)

    def put(self, request: Request, slot_id: int) -> Response:
        return self._update_slot(request, slot_id, partial=False)

    def delete(self, request: Request, slot_id: int) -> Response:
        doctor = _resolve_doctor_profile(request.user)
        with transaction.atomic():
            slot = AvailabilitySlot.objects.filter(
                pk=slot_id, doctor=doctor
            ).first()
            if slot is None:
                raise RetaraAPIError(
                    "slot_not_found",
                    "Availability slot not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            slot.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


def _extract_directory_filters(request: Request) -> tuple[str, str, str, str]:
    """Extract and trim common doctor/clinic directory search parameters."""
    query = request.query_params.get("q", "").strip()
    name = request.query_params.get("name", "").strip()
    city = request.query_params.get("city", "").strip()
    specialty = request.query_params.get("specialty", "").strip()
    return query, name, city, specialty


def _paginate_directory(
    view: APIView,
    request: Request,
    queryset: Any,
    serializer_fn: Callable[[Any], dict[str, Any]],
) -> Response:
    """Paginate an ordered directory queryset using DRF's default page size."""
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    items = [serializer_fn(item) for item in page]
    return paginator.get_paginated_response(items)


class BaseDoctorDirectoryView(APIView):
    """Shared access and visibility rules for directory reads."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted]

    def get_queryset(self):
        return Doctor.objects.select_related("user", "clinic").filter(
            is_active=True,
            user__is_active=True,
            clinic__is_active=True,
            clinic__admin_user__is_active=True,
        )


class DoctorDetailView(BaseDoctorDirectoryView):
    """Public profile with upcoming scheduled windows."""

    def get(self, request: Request, doctor_id: int) -> Response:
        upcoming = AvailabilitySlot.objects.filter(slot_start__gte=timezone.now())
        doctor = (
            self.get_queryset()
            .prefetch_related(Prefetch("availability_slots", queryset=upcoming))
            .filter(pk=doctor_id)
            .first()
        )
        if doctor is None:
            raise RetaraAPIError(
                "doctor_profile_not_found",
                "Doctor profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return Response({"doctor": serialize_public_doctor(doctor)})


class DoctorListView(BaseDoctorDirectoryView):
    """Authenticated active-only doctor directory with optional search filters."""

    def get(self, request: Request) -> Response:
        queryset = self.get_queryset().prefetch_related("availability_slots").order_by("id")

        query, name, city, specialty = _extract_directory_filters(request)

        if name:
            queryset = queryset.filter(full_name__icontains=name)
        if specialty:
            queryset = queryset.filter(specialty__icontains=specialty)
        if city:
            queryset = queryset.filter(city__icontains=city)
        if query:
            queryset = queryset.filter(
                Q(full_name__icontains=query)
                | Q(specialty__icontains=query)
                | Q(city__icontains=query)
                | Q(clinic__name__icontains=query)
            )

        return _paginate_directory(self, request, queryset, serialize_public_doctor)


class ClinicListView(APIView):
    """Authenticated active-only clinic directory with optional search filters."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted]

    def get(self, request: Request) -> Response:
        eligible_doctors_qs = Doctor.objects.filter(
            is_active=True,
            user__is_active=True,
        ).order_by("id")
        eligible_doctor_subquery = eligible_doctors_qs.filter(clinic_id=OuterRef("pk"))

        queryset = (
            Clinic.objects.filter(is_active=True, admin_user__is_active=True)
            .prefetch_related(
                Prefetch(
                    "doctors",
                    queryset=eligible_doctors_qs,
                    to_attr="active_doctors",
                )
            )
            .order_by("id")
        )

        query, name, city, specialty = _extract_directory_filters(request)

        if name:
            queryset = queryset.filter(name__icontains=name)
        if city:
            queryset = queryset.filter(city__icontains=city)
        if specialty:
            queryset = queryset.filter(
                Exists(eligible_doctor_subquery.filter(specialty__icontains=specialty))
            )
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(city__icontains=query)
                | Q(address__icontains=query)
                | Exists(eligible_doctor_subquery.filter(specialty__icontains=query))
            )

        return _paginate_directory(self, request, queryset, serialize_public_clinic)


class PatientAnalysisConsentView(APIView):
    """Records and reports eye-image analysis consent (CON-01 / S2-12).

    GET  -> current consent status for the signed-in patient.
    POST -> record consent for the current consent-text version (idempotent).
    """

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]

    def _payload(self, user: User, consent: ImageAnalysisConsent | None) -> dict[str, Any]:
        return {
            "consent": {
                "granted": consent is not None,
                "version": consent.version if consent else ANALYSIS_CONSENT_VERSION,
                "granted_at": consent.granted_at if consent else None,
                "current_version": ANALYSIS_CONSENT_VERSION,
            }
        }

    def get(self, request: Request) -> Response:
        consent = (
            ImageAnalysisConsent.objects.filter(
                user=request.user, version=ANALYSIS_CONSENT_VERSION
            )
            .order_by("-granted_at")
            .first()
        )
        return Response(self._payload(request.user, consent), status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        consent, created = ImageAnalysisConsent.objects.get_or_create(
            user=request.user,
            version=ANALYSIS_CONSENT_VERSION,
        )
        if created:
            AuditLog.objects.create(
                actor_user=request.user,
                action="analysis_consent_granted",
                entity_type="image_analysis_consent",
                entity_id=consent.id,
                ip_address=_client_ip(request),
                changes={"version": consent.version},
            )
        return Response(
            self._payload(request.user, consent),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class PatientScreeningUploadView(APIView):
    """Stores one eye-image upload in the agreed private folder (IMG-01 / IMG-02).

    S2-17: accepts JPEG/PNG up to the 10 MB limit, gated on analysis consent
    (CON-01) and written under the ai-services upload folder (RET-98 / IMG-06).
    S2-20: records the image type the patient selected (fundus / front_eye).
    """

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]
    MAX_UPLOAD_BYTES = 10 * 1024 * 1024
    ALLOWED_MIME_TYPES = {"image/jpeg": "jpg", "image/png": "png"}
    ALLOWED_IMAGE_TYPES = {c[0] for c in ScreeningUpload.IMAGE_TYPE_CHOICES}
    ALLOWED_EYE_SIDES = {"left", "right", "unknown"}

    @staticmethod
    def _sniff_mime(data: bytes) -> str | None:
        for mime, magic in (
            ("image/jpeg", b"\xff\xd8\xff"),
            ("image/png", b"\x89PNG\r\n\x1a\n"),
        ):
            if data.startswith(magic):
                return mime
        return None

    def post(self, request: Request) -> Response:
        upload = request.FILES.get("file")
        if upload is None:
            return Response(
                {
                    "code": "validation_error",
                    "message": "An eye image file is required.",
                    "errors": {"file": ["Please select an image file to upload."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if upload.size is not None and upload.size > self.MAX_UPLOAD_BYTES:
            return Response(
                {
                    "code": "file_too_large",
                    "message": "Image exceeds the 10 MB maximum file size.",
                },
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        # CON-01 / S2-13: analysis is blocked until consent is recorded.
        consent = ImageAnalysisConsent.objects.filter(
            user=request.user, version=ANALYSIS_CONSENT_VERSION
        ).first()
        if consent is None:
            return Response(
                {
                    "code": "consent_required",
                    "message": (
                        "Analysis consent must be accepted before an eye image "
                        "can be submitted for analysis."
                    ),
                    "current_version": ANALYSIS_CONSENT_VERSION,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        image_type = str(request.data.get("image_type", "fundus")).strip().lower()
        if image_type not in self.ALLOWED_IMAGE_TYPES:
            return Response(
                {
                    "code": "invalid_image_type",
                    "message": (
                        "Image type must be 'fundus' or 'front_eye'."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        eye_side = str(request.data.get("eye_side", "unknown")).strip().lower()
        if eye_side not in self.ALLOWED_EYE_SIDES:
            eye_side = "unknown"

        file_bytes = upload.read()
        if not file_bytes:
            return Response(
                {
                    "code": "empty_file",
                    "message": "Uploaded image file is empty.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(file_bytes) > self.MAX_UPLOAD_BYTES:
            return Response(
                {
                    "code": "file_too_large",
                    "message": "Image exceeds the 10 MB maximum file size.",
                },
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        # IMG-01 AC: only real JPEG/PNG images are accepted (declared type and
        # magic bytes must agree).
        declared = (getattr(upload, "content_type", None) or "").lower()
        sniffed = self._sniff_mime(file_bytes)
        if declared not in self.ALLOWED_MIME_TYPES or sniffed != declared:
            return Response(
                {
                    "code": "unsupported_image_type",
                    "message": "Only JPEG or PNG images are accepted.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        base_dir = Path(settings.EYE_SCAN_STORAGE_DIR).resolve()
        storage_key = f"scans/{uuid.uuid4().hex}.{self.ALLOWED_MIME_TYPES[declared]}"
        target = (base_dir / storage_key).resolve()
        if base_dir not in target.parents:
            raise RetaraAPIError(
                "storage_error",
                "Could not store the image. Please try again.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(file_bytes)
        except OSError:
            raise RetaraAPIError(
                "storage_error",
                "Could not store the image. Please try again.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        screening_upload = ScreeningUpload.objects.create(
            user=request.user,
            consent=consent,
            image_type=image_type,
            eye_side=eye_side,
            mime_type=declared,
            file_size_bytes=len(file_bytes),
            sha256=hashlib.sha256(file_bytes).hexdigest(),
            storage_key=storage_key,
        )
        AuditLog.objects.create(
            actor_user=request.user,
            action="screening_image_uploaded",
            entity_type="screening_upload",
            entity_id=screening_upload.id,
            ip_address=_client_ip(request),
            changes={
                "image_type": image_type,
                "eye_side": eye_side,
                "mime_type": declared,
                "file_size_bytes": len(file_bytes),
            },
        )

        return Response(
            {
                "upload": {
                    "id": screening_upload.id,
                    "image_type": screening_upload.image_type,
                    "eye_side": screening_upload.eye_side,
                    "mime_type": screening_upload.mime_type,
                    "file_size_bytes": screening_upload.file_size_bytes,
                    "uploaded_at": screening_upload.uploaded_at,
                }
            },
            status=status.HTTP_201_CREATED,
        )


class PatientScreeningValidateView(APIView):
    """Django-mediated image validation proxy to FastAPI AI Services (RET-77 / SCR-04)."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]
    MAX_UPLOAD_BYTES = 10 * 1024 * 1024
    ALLOWED_EYE_SIDES = {"left", "right", "unknown"}
    ALLOWED_SOURCES = {"upload", "camera"}

    def post(self, request: Request) -> Response:
        from .ai_client import AIServiceUnavailableError, forward_image_validation

        upload = request.FILES.get("file")
        if upload is None:
            return Response(
                {
                    "code": "validation_error",
                    "message": "An eye image file is required.",
                    "errors": {"file": ["Please select an image file to validate."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if upload.size is not None and upload.size > self.MAX_UPLOAD_BYTES:
            return Response(
                {
                    "code": "file_too_large",
                    "message": "Image exceeds the 10 MB maximum file size.",
                },
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        eye_side = str(request.data.get("eye_side", "unknown")).strip().lower()
        if eye_side not in self.ALLOWED_EYE_SIDES:
            eye_side = "unknown"

        source = str(request.data.get("source", "upload")).strip().lower()
        if source not in self.ALLOWED_SOURCES:
            source = "upload"

        device_model = str(request.data.get("device_model", "")).strip()[:80] or None

        # CON-01 / S2-13: analysis is blocked until consent is recorded.
        if not ImageAnalysisConsent.objects.filter(
            user=request.user, version=ANALYSIS_CONSENT_VERSION
        ).exists():
            return Response(
                {
                    "code": "consent_required",
                    "message": (
                        "Analysis consent must be accepted before an eye image "
                        "can be submitted for analysis."
                    ),
                    "current_version": ANALYSIS_CONSENT_VERSION,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        file_bytes = upload.read()
        if not file_bytes:
            return Response(
                {
                    "code": "empty_file",
                    "message": "Uploaded image file is empty.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(file_bytes) > self.MAX_UPLOAD_BYTES:
            return Response(
                {
                    "code": "file_too_large",
                    "message": "Image exceeds the 10 MB maximum file size.",
                },
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        consent_record = ConsentRecord.objects.filter(user=request.user).first()
        content_type = getattr(upload, "content_type", None) or "application/octet-stream"

        try:
            ai_res = forward_image_validation(
                file_bytes=file_bytes,
                filename=getattr(upload, "name", "scan.jpg"),
                content_type=content_type,
                user_id=request.user.id,
                consent_record_id=consent_record.id if consent_record else None,
                eye_side=eye_side,
                source=source,
                device_model=device_model,
            )
        except AIServiceUnavailableError:
            return Response(
                {
                    "code": "ai_service_unavailable",
                    "message": (
                        "The AI image validation service is currently unavailable. "
                        "Please try again shortly."
                    ),
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if 200 <= ai_res.status_code < 300:
            payload = ai_res.payload
            routing = payload.get("routing") or {}
            AuditLog.objects.create(
                actor_user=request.user,
                action="screening_image_validated",
                entity_type="eye_scan",
                entity_id=payload.get("scan_id"),
                ip_address=_client_ip(request),
                changes={
                    "modality": payload.get("modality"),
                    "accepted": payload.get("accepted"),
                    "quality_status": payload.get("quality_status"),
                    "screening_eligible": payload.get("screening_eligible"),
                    "eye_side": eye_side,
                    "routing_destination": routing.get("selected_destination"),
                    "routing_status": routing.get("routing_status"),
                },
            )
            return Response(payload, status=ai_res.status_code)

        return Response(
            {
                "code": ai_res.payload.get("code", "validation_failed"),
                "message": ai_res.payload.get("message", "Image validation failed."),
            },
            status=ai_res.status_code,
        )


class PatientScreeningSummaryView(APIView):
    """Returns real eye_scan counts and recent scans owned strictly by request.user."""

    permission_classes = [IsAuthenticated, PasswordChangeCompleted, IsPatient]

    def get(self, request: Request) -> Response:
        from django.db import DatabaseError, connection, transaction

        total_scans = 0
        accepted_scans = 0
        rejected_scans = 0
        recent_scans: list[dict[str, object]] = []

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT
                            COUNT(*) AS total_scans,
                            COUNT(*) FILTER (WHERE validation_status = 'accepted') AS accepted_scans,
                            COUNT(*) FILTER (WHERE validation_status = 'rejected') AS rejected_scans
                        FROM eye_scan
                        WHERE user_id = %s
                        """,
                        [request.user.id],
                    )
                    row = cursor.fetchone()
                    if row:
                        total_scans = int(row[0] or 0)
                        accepted_scans = int(row[1] or 0)
                        rejected_scans = int(row[2] or 0)

                    cursor.execute(
                        """
                        SELECT
                            es.id,
                            es.image_type,
                            es.eye_side,
                            es.validation_status,
                            es.validation_label,
                            es.validation_confidence,
                            es.reject_reason,
                            es.quality_score,
                            es.uploaded_at,
                            rl.selected_destination,
                            rl.routing_status
                        FROM eye_scan es
                        LEFT JOIN LATERAL (
                            SELECT selected_destination, routing_status
                            FROM routing_logs
                            WHERE scan_id = es.id
                            ORDER BY id DESC
                            LIMIT 1
                        ) rl ON TRUE
                        WHERE es.user_id = %s
                        ORDER BY es.uploaded_at DESC, es.id DESC
                        LIMIT 5
                        """,
                        [request.user.id],
                    )
                    for r in cursor.fetchall():
                        recent_scans.append(
                            {
                                "id": r[0],
                                "image_type": r[1],
                                "eye_side": r[2],
                                "validation_status": r[3],
                                "validation_label": r[4],
                                "validation_confidence": r[5],
                                "reject_reason": r[6],
                                "quality_score": r[7],
                                "uploaded_at": r[8].isoformat() if r[8] else None,
                                "routing_destination": r[9],
                                "routing_status": r[10],
                            }
                        )
        except DatabaseError:
            # eye_scan / routing_logs are managed by ai-services Alembic migrations;
            # return empty summary safely if not migrated in an isolated test DB.
            pass

        return Response(
            {
                "total_scans": total_scans,
                "accepted_scans": accepted_scans,
                "rejected_scans": rejected_scans,
                "recent_scans": recent_scans,
            },
            status=status.HTTP_200_OK,
        )


class PatientScanImageView(APIView):
    """Serves one stored eye-scan image to its owner or an authorized doctor.

    RET-98 / IMG-06 (S2-15): images stay in the agreed ai-services upload
    folder and are never publicly served; this endpoint is the only read path
    and enforces owner/doctor access before touching the filesystem.
    """

    permission_classes = [IsAuthenticated, PasswordChangeCompleted]

    _EXT_CONTENT_TYPES = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }

    def get(self, request: Request, scan_id: int) -> FileResponse:
        from django.db import DatabaseError, connection

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT user_id, storage_key FROM eye_scan WHERE id = %s",
                    [scan_id],
                )
                row = cursor.fetchone()
        except DatabaseError:
            # eye_scan is managed by ai-services Alembic migrations; treat a
            # missing table like a missing scan in an isolated test DB.
            row = None

        if row is None:
            # Not an ai-services eye_scan: check Django-owned uploads (S2-17).
            screening_upload = ScreeningUpload.objects.filter(id=scan_id).first()
            if screening_upload is None:
                raise RetaraAPIError(
                    "scan_not_found",
                    "Eye scan not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            owner_id, storage_key = (
                screening_upload.user_id,
                screening_upload.storage_key,
            )
        else:
            owner_id, storage_key = int(row[0]), str(row[1])
        is_owner = owner_id == request.user.id
        is_doctor = bool(
            request.user.role_id and request.user.role.code == RoleCode.DOCTOR
        )
        if not (is_owner or is_doctor):
            raise RetaraAPIError(
                "forbidden",
                "You do not have access to this image.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        base_dir = Path(settings.EYE_SCAN_STORAGE_DIR).resolve()
        target = (base_dir / storage_key).resolve()
        # Reject path traversal and anything stored outside the agreed folder.
        if base_dir not in target.parents or not target.is_file():
            raise RetaraAPIError(
                "scan_not_found",
                "Eye scan not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        content_type = self._EXT_CONTENT_TYPES.get(
            target.suffix.lower(), "application/octet-stream"
        )
        response = FileResponse(target.open("rb"), content_type=content_type)
        response["Content-Disposition"] = f'inline; filename="{target.name}"'
        response["Cache-Control"] = "private, no-store"
        return response
