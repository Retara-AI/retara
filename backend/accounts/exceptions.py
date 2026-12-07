from typing import Any

from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, Throttled
from rest_framework.response import Response
from rest_framework.views import exception_handler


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
    elif isinstance(exc, Throttled):
        response.status_code = status.HTTP_429_TOO_MANY_REQUESTS
        response.data = {
            "code": "too_many_requests",
            "message": "Too many sign-in attempts. Please wait a moment and try again.",
        }

    return response
