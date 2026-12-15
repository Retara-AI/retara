from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from rest_framework import status
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied
from rest_framework.permissions import BasePermission

from .models import RoleCode, User


class PasswordChangeRequired(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = {
        "code": "password_change_required",
        "message": "You must choose a new password before continuing.",
    }

ROLE_LABELS: dict[str, str] = {
    RoleCode.SUPER_ADMIN: "Super Admin",
    RoleCode.CLINIC_ADMIN: "Clinic Administrator",
    RoleCode.DOCTOR: "Doctor",
    RoleCode.PHARMACY_USER: "Pharmacy User",
    RoleCode.PATIENT: "Patient",
}

ROLE_WORKSPACES: dict[str, dict[str, Any]] = {
    RoleCode.PATIENT: {
        "slug": "patient",
        "title": "Patient workspace",
        "role": RoleCode.PATIENT,
        "role_label": "Patient",
        "description": (
            "Your eye-health home: screening, reports, doctors, appointments "
            "and pharmacy orders."
        ),
        "navigation": [
            {"key": "dashboard", "label": "Dashboard"},
            {"key": "screening", "label": "Screening"},
            {"key": "records", "label": "Records"},
            {"key": "doctors", "label": "Doctors"},
            {"key": "assistant", "label": "AI assistant"},
            {"key": "pharmacy", "label": "Pharmacy"},
        ],
    },
    RoleCode.DOCTOR: {
        "slug": "doctor",
        "title": "Doctor workspace",
        "role": RoleCode.DOCTOR,
        "role_label": "Doctor",
        "description": (
            "Review referred screenings, run consultations and manage your "
            "clinical schedule."
        ),
        "navigation": [
            {"key": "dashboard", "label": "Dashboard"},
            {"key": "consultations", "label": "Consultations"},
            {"key": "patients", "label": "Patients"},
            {"key": "schedule", "label": "Schedule"},
        ],
    },
    RoleCode.CLINIC_ADMIN: {
        "slug": "clinic-admin",
        "title": "Clinic admin workspace",
        "role": RoleCode.CLINIC_ADMIN,
        "role_label": "Clinic Administrator",
        "description": (
            "Manage your clinic team, appointment calendar and doctor onboarding."
        ),
        "navigation": [
            {"key": "dashboard", "label": "Dashboard"},
            {"key": "calendar", "label": "Appointments"},
            {"key": "doctors", "label": "Doctors"},
            {"key": "settings", "label": "Clinic settings"},
        ],
    },
    RoleCode.PHARMACY_USER: {
        "slug": "pharmacy",
        "title": "Pharmacy workspace",
        "role": RoleCode.PHARMACY_USER,
        "role_label": "Pharmacy User",
        "description": (
            "Manage the medicine catalogue, branch stock and order fulfilment queue."
        ),
        "navigation": [
            {"key": "dashboard", "label": "Dashboard"},
            {"key": "catalogue", "label": "Catalogue"},
            {"key": "orders", "label": "Order requests"},
            {"key": "settings", "label": "Branch settings"},
        ],
    },
    RoleCode.SUPER_ADMIN: {
        "slug": "super-admin",
        "title": "Super admin workspace",
        "role": RoleCode.SUPER_ADMIN,
        "role_label": "Super Admin",
        "description": (
            "Platform-wide oversight of clinics, pharmacies, AI metrics and audit logs."
        ),
        "navigation": [
            {"key": "dashboard", "label": "Dashboard"},
            {"key": "clinics", "label": "Eye clinics"},
            {"key": "pharmacies", "label": "Pharmacies"},
            {"key": "audit", "label": "Audit logs"},
            {"key": "settings", "label": "System settings"},
        ],
    },
}

WORKSPACES_BY_SLUG: dict[str, dict[str, Any]] = {
    workspace["slug"]: workspace for workspace in ROLE_WORKSPACES.values()
}

# Dashboard summary cards, served by GET /api/workspaces/<slug>/.
#
# status = "live"    -> the value is queried from the database on every request
# status = "planned" -> the backing table belongs to a ticket that has not landed
#                       yet (Clinic/Pharmacy/DoctorProfile/AuditLog/screening), so
#                       the API returns value=null and the UI shows "Coming soon"
#                       instead of a fake 0.
ROLE_SUMMARY: dict[str, list[dict[str, Any]]] = {
    RoleCode.PATIENT: [
        {
            "key": "screening",
            "label": "Screening",
            "caption": "Your next eye check",
            "status": "planned",
        },
        {
            "key": "appointments",
            "label": "Appointments",
            "caption": "No upcoming visits",
            "status": "planned",
        },
        {
            "key": "reports",
            "label": "Reports",
            "caption": "Shared by your doctor",
            "status": "planned",
        },
    ],
    RoleCode.DOCTOR: [
        {
            "key": "referred_screenings",
            "label": "Referred screenings",
            "caption": "Waiting for review",
            "status": "planned",
        },
        {
            "key": "consultations_today",
            "label": "Today",
            "caption": "Consultations scheduled",
            "status": "planned",
        },
        {
            "key": "patients",
            "label": "Patients",
            "caption": "Under your care",
            "status": "planned",
        },
    ],
    RoleCode.CLINIC_ADMIN: [
        {
            "key": "doctors",
            "label": "Doctors",
            "caption": "Active in this clinic",
            "status": "planned",
        },
        {
            "key": "appointments",
            "label": "Appointments",
            "caption": "Scheduled today",
            "status": "planned",
        },
        {
            "key": "clinic_setup",
            "label": "Clinic setup",
            "caption": "Profile and hours",
            "status": "planned",
        },
    ],
    RoleCode.PHARMACY_USER: [
        {
            "key": "order_requests",
            "label": "Order requests",
            "caption": "Awaiting fulfilment",
            "status": "planned",
        },
        {
            "key": "catalogue",
            "label": "Catalogue",
            "caption": "Medicines listed",
            "status": "planned",
        },
        {
            "key": "branch",
            "label": "Branch",
            "caption": "Pharmacy profile",
            "status": "planned",
        },
    ],
    RoleCode.SUPER_ADMIN: [
        {
            "key": "clinics",
            "label": "Eye clinics",
            "caption": "Onboarded",
            "status": "planned",
        },
        {
            "key": "pharmacies",
            "label": "Pharmacies",
            "caption": "Onboarded",
            "status": "planned",
        },
        {
            "key": "active_users",
            "label": "Active users",
            "caption": "Across all roles",
            "status": "live",
        },
    ],
}


def user_role_code(user: User | None) -> str | None:
    if not user or not user.is_authenticated:
        return None
    role = getattr(user, "role", None)
    return role.code if role is not None else None


def role_label(role_code: str | None) -> str | None:
    return ROLE_LABELS.get(role_code) if role_code else None


class PasswordChangeCompleted(BasePermission):
    """Deny access when a first-login password change is still pending."""

    def has_permission(self, request: Any, view: Any) -> bool:
        if getattr(view, "allow_pending_password_change", False):
            return True
        user = getattr(request, "user", None)
        if (
            user is not None
            and getattr(user, "is_authenticated", False)
            and getattr(user, "requires_password_change", False)
        ):
            raise PasswordChangeRequired()
        return True


class RolePermission(BasePermission):
    role_code: str | None = None
    message = "You do not have permission to access this resource."

    def has_permission(self, request: Any, view: Any) -> bool:
        return user_role_code(request.user) == self.role_code


class IsPatient(RolePermission):
    role_code = RoleCode.PATIENT


class IsDoctor(RolePermission):
    role_code = RoleCode.DOCTOR


class IsClinicAdmin(RolePermission):
    role_code = RoleCode.CLINIC_ADMIN


class IsPharmacyUser(RolePermission):
    role_code = RoleCode.PHARMACY_USER


class IsSuperAdmin(RolePermission):
    role_code = RoleCode.SUPER_ADMIN


class RoleRequiredMixin:
    required_roles: tuple[str, ...] = ()

    def dispatch(self, request: Any, *args: Any, **kwargs: Any) -> Any:
        role = user_role_code(request.user)
        if role is None:
            raise NotAuthenticated()
        if role not in self.required_roles:
            raise PermissionDenied()
        return super().dispatch(request, *args, **kwargs)


def role_required(*role_codes: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(request: Any, *args: Any, **kwargs: Any) -> Any:
            role = user_role_code(request.user)
            if role is None:
                raise NotAuthenticated()
            if role not in role_codes:
                raise PermissionDenied()
            return view(request, *args, **kwargs)

        return wrapped

    return decorator
