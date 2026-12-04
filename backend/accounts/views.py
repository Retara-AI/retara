from __future__ import annotations

import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .authentication import EnforceCsrfOnlyAuthentication
from .exceptions import RetaraAPIError
from .models import ConsentRecord, EmailToken, RoleCode, User
from .permissions import (
    WORKSPACES_BY_SLUG,
    IsClinicAdmin,
    IsDoctor,
    IsPatient,
    IsPharmacyUser,
    IsSuperAdmin,
)
from .serializers import LoginSerializer, RegisterSerializer, serialize_user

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

    @method_decorator(ensure_csrf_cookie)
    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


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

    def post(self, request: Request) -> Response:
        auth_logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response({"user": serialize_user(request.user)}, status=status.HTTP_200_OK)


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


class BaseWorkspaceView(APIView):
    permission_classes = [IsAuthenticated]
    workspace_slug = ""

    def get(self, request: Request) -> Response:
        workspace = WORKSPACES_BY_SLUG[self.workspace_slug]
        return Response(
            {"workspace": workspace},
            status=status.HTTP_200_OK,
        )


class PatientWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, IsPatient]
    workspace_slug = "patient"


class DoctorWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, IsDoctor]
    workspace_slug = "doctor"


class ClinicAdminWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, IsClinicAdmin]
    workspace_slug = "clinic-admin"


class PharmacyWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, IsPharmacyUser]
    workspace_slug = "pharmacy"


class SuperAdminWorkspaceView(BaseWorkspaceView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    workspace_slug = "super-admin"
