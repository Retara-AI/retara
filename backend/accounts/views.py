from __future__ import annotations

import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .authentication import EnforceCsrfOnlyAuthentication
from .models import Clinic, DoctorProfile, RoleCode, User
from .serializers import (
    ClinicDoctorSerializer,
    ClinicSearchSerializer,
    CreateDoctorSerializer,
    DoctorSearchSerializer,
    LoginSerializer,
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


class DoctorSearchView(ListAPIView):
    """Paginated search of active doctors by name, city and specialty (DISC-01)."""

    serializer_class = DoctorSearchSerializer

    def get_queryset(self) -> QuerySet[DoctorProfile]:
        params = self.request.query_params
        query = (params.get("q") or "").strip()
        city = (params.get("city") or "").strip()
        specialty = (params.get("specialty") or "").strip()

        queryset = DoctorProfile.objects.filter(
            user__is_active=True,
            clinic__is_active=True,
        ).select_related("user", "clinic")

        if query:
            queryset = queryset.filter(
                Q(first_name__icontains=query) | Q(last_name__icontains=query)
            )
        if city:
            queryset = queryset.filter(clinic__city__icontains=city)
        if specialty:
            queryset = queryset.filter(specialty__icontains=specialty)
        return queryset


class ClinicSearchView(ListAPIView):
    """Paginated search of active clinics by name and city (DISC-01)."""

    serializer_class = ClinicSearchSerializer

    def get_queryset(self) -> QuerySet[Clinic]:
        params = self.request.query_params
        query = (params.get("q") or "").strip()
        city = (params.get("city") or "").strip()

        queryset = Clinic.objects.filter(is_active=True)
        if query:
            queryset = queryset.filter(name__icontains=query)
        if city:
            queryset = queryset.filter(city__icontains=city)
        return queryset


def _resolve_admin_clinic(user: User) -> tuple[Clinic | None, str, str]:
    """Return (clinic, error_code, error_message) for a requesting user."""
    if user.role.code != RoleCode.CLINIC_ADMIN:
        return (
            None,
            "forbidden",
            "Only Clinic Administrators can manage clinic doctors.",
        )
    clinic = Clinic.objects.filter(admin=user).first()
    if clinic is None:
        return (
            None,
            "no_clinic",
            "Your account is not linked to a clinic yet. Contact the Super Admin.",
        )
    return clinic, "", ""


def _validation_message(serializer: CreateDoctorSerializer) -> str:
    parts: list[str] = []
    for field_errors in serializer.errors.values():
        for message in field_errors:
            parts.append(str(message))
    return " ".join(parts) or "Invalid input."


def _paginate(queryset, request: Request, serializer_class) -> Response:
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True)
    return paginator.get_paginated_response(serializer.data)


class ClinicDoctorsView(APIView):
    """List and create doctor accounts for the administrator's own clinic (CLN-02)."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        clinic, error_code, error_message = _resolve_admin_clinic(request.user)
        if clinic is None:
            return Response(
                {"code": error_code, "message": error_message},
                status=status.HTTP_403_FORBIDDEN,
            )

        queryset = DoctorProfile.objects.filter(
            clinic=clinic,
            user__is_active=True,
        ).select_related("user", "clinic")
        return _paginate(queryset, request, ClinicDoctorSerializer)

    def post(self, request: Request) -> Response:
        clinic, error_code, error_message = _resolve_admin_clinic(request.user)
        if clinic is None:
            return Response(
                {"code": error_code, "message": error_message},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CreateDoctorSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "code": "validation_error",
                    "message": _validation_message(serializer),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        if User.objects.filter(username=data["username"]).exists():
            return Response(
                {
                    "code": "validation_error",
                    "message": "That username is already taken.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(email__iexact=data["email"]).exists():
            return Response(
                {
                    "code": "validation_error",
                    "message": "An account with that email already exists.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        temporary_password = get_random_string(16)
        try:
            with transaction.atomic():
                doctor_user = User.objects.create_user(
                    username=data["username"],
                    email=data["email"],
                    password=temporary_password,
                    role_code=RoleCode.DOCTOR,
                    created_by=request.user,
                    is_active=True,
                    is_email_verified=False,
                    must_change_password=True,
                )
                profile = DoctorProfile.objects.create(
                    user=doctor_user,
                    clinic=clinic,
                    first_name=data["first_name"],
                    last_name=data["last_name"],
                    specialty=data["specialty"],
                )
        except IntegrityError:
            return Response(
                {
                    "code": "validation_error",
                    "message": "An account with that username or email already exists.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        send_mail(
            subject="Your Retara doctor account",
            message=(
                f"Hello {profile.first_name},\n\n"
                f"An account has been created for you at {clinic.name}.\n\n"
                f"Username: {doctor_user.username}\n"
                f"Temporary password: {temporary_password}\n\n"
                "Sign in with these credentials and change your password when "
                "prompted. You must change your password before you can continue.\n\n"
                "If you did not expect this account, contact your clinic "
                "administrator.\n\n"
                "— Retara Team\n"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[doctor_user.email],
        )

        return Response(
            {
                "message": (
                    "Doctor account created. Initial credentials have been "
                    "emailed to the doctor."
                ),
                "doctor": ClinicDoctorSerializer(profile).data,
            },
            status=status.HTTP_201_CREATED,
        )
