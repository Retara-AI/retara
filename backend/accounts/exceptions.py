import math
from typing import Any

from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


class RetaraAPIError(APIException):
    """API exception with a stable machine-readable code and a user-facing message."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        self.status_code = status_code
        self.detail = {"code": code, "message": message}


def retara_exception_handler(
    exc: Exception, context: dict[str, Any]
) -> Response | None:
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        response.status_code = status.HTTP_401_UNAUTHORIZED
        response.data = {
            "code": "not_authenticated",
            "message": "Authentication credentials were not provided or have expired.",
        }
    elif isinstance(exc, ValidationError):
        detail = response.data
        message = "Please review the highlighted fields and try again."
        if isinstance(detail, dict):
            for value in detail.values():
                if isinstance(value, (list, tuple)) and value:
                    message = str(value[0])
                    break
                if isinstance(value, str):
                    message = value
                    break
        response.data = {
            "code": "validation_error",
            "message": message,
            "fields": detail,
        }
    elif isinstance(exc, PermissionDenied):
        response.status_code = status.HTTP_403_FORBIDDEN
        response.data = {
            "code": "forbidden",
            "message": "You do not have permission to access this resource.",
        }
    elif isinstance(exc, Throttled):
        response.status_code = status.HTTP_429_TOO_MANY_REQUESTS
        data: dict[str, Any] = {
            "code": "too_many_requests",
            # Generic on purpose: this handler serves login, register,
            # resend verification and password reset.
            "message": "Too many requests. Please wait a moment and try again.",
        }
        if exc.wait is not None:
            retry_after = math.ceil(exc.wait)
            data["retry_after"] = retry_after
            response["Retry-After"] = str(retry_after)
        response.data = data

    return response
