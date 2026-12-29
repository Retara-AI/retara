from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("auth/csrf/", views.CsrfCookieView.as_view(), name="auth-csrf"),
    path(
        "auth/password-policy/",
        views.PasswordPolicyView.as_view(),
        name="auth-password-policy",
    ),
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email/", views.VerifyEmailView.as_view(), name="auth-verify-email"),
    path(
        "auth/verify-email/resend/",
        views.ResendVerificationEmailView.as_view(),
        name="auth-verify-email-resend",
    ),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", views.MeView.as_view(), name="auth-me"),
    path(
        "auth/change-password/",
        views.ChangePasswordView.as_view(),
        name="auth-change-password",
    ),
    path(
        "auth/password-reset/",
        views.PasswordResetRequestView.as_view(),
        name="auth-password-reset",
    ),
    path(
        "auth/password-reset/confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path(
        "workspaces/patient/",
        views.PatientWorkspaceView.as_view(),
        name="workspace-patient",
    ),
    path(
        "workspaces/doctor/",
        views.DoctorWorkspaceView.as_view(),
        name="workspace-doctor",
    ),
    path(
        "workspaces/clinic-admin/",
        views.ClinicAdminWorkspaceView.as_view(),
        name="workspace-clinic-admin",
    ),
    path(
        "workspaces/pharmacy/",
        views.PharmacyWorkspaceView.as_view(),
        name="workspace-pharmacy",
    ),
    path(
        "workspaces/super-admin/",
        views.SuperAdminWorkspaceView.as_view(),
        name="workspace-super-admin",
    ),
    path(
        "admin/accounts/",
        views.SuperAdminAccountCreateView.as_view(),
        name="admin-account-create",
    ),
    path(
        "clinic/doctors/",
        views.ClinicDoctorCreateView.as_view(),
        name="clinic-doctor-create",
    ),
    path(
        "doctors/",
        views.DoctorListView.as_view(),
        name="doctor-list",
    ),
    path(
        "doctors/<int:doctor_id>/",
        views.DoctorDetailView.as_view(),
        name="doctor-detail",
    ),
    path(
        "clinics/",
        views.ClinicListView.as_view(),
        name="clinic-list",
    ),
    path(
        "patients/me/profile/",
        views.PatientMeProfileView.as_view(),
        name="patient-me-profile",
    ),
    path(
        "doctors/me/profile/",
        views.DoctorMeProfileView.as_view(),
        name="doctor-me-profile",
    ),
    path(
        "doctors/patients/<int:patient_id>/health-info/",
        views.DoctorPatientHealthInfoView.as_view(),
        name="doctor-patient-health-info",
    ),
    path(
        "doctors/me/slots/",
        views.DoctorMeSlotListCreateView.as_view(),
        name="doctor-me-slots",
    ),
    path(
        "doctors/me/slots/<int:slot_id>/",
        views.DoctorMeSlotDetailView.as_view(),
        name="doctor-me-slot-detail",
    ),
    path(
        "patient/screening/validate/",
        views.PatientScreeningValidateView.as_view(),
        name="patient-screening-validate",
    ),
    path(
        "patient/screening/summary/",
        views.PatientScreeningSummaryView.as_view(),
        name="patient-screening-summary",
    ),
]
