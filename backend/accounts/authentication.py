from rest_framework.authentication import SessionAuthentication
from rest_framework.request import Request

from .models import User


class CookieSessionAuthentication(SessionAuthentication):
    """
    SessionAuthentication subclass that emits a WWW-Authenticate header so DRF
    returns HTTP 401 instead of 403 for unauthenticated requests.
    """

    def authenticate_header(self, request: Request) -> str:
        return "Session"


class EnforceCsrfOnlyAuthentication(CookieSessionAuthentication):
    """
    Enforces Django CSRF validation on anonymous POST auth endpoints (login/logout)
    where DRF's default SessionAuthentication skips CSRF for unauthenticated users.
    """

    def authenticate(self, request: Request) -> tuple[User, None] | None:
        self.enforce_csrf(request)
        return None
