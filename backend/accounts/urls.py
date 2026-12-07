from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("auth/csrf/", views.CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", views.MeView.as_view(), name="auth-me"),
    path("doctors/search/", views.DoctorSearchView.as_view(), name="doctor-search"),
    path("clinics/search/", views.ClinicSearchView.as_view(), name="clinic-search"),
    path("clinics/doctors/", views.ClinicDoctorsView.as_view(), name="clinic-doctors"),
]
