from __future__ import annotations

import math
from datetime import timedelta

from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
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
from .models import User
from .serializers import LoginSerializer, serialize_user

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
