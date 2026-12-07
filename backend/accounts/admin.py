from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Clinic, DoctorProfile, Role, User


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "role")


class CustomUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = (
            "username",
            "email",
            "role",
            "created_by",
            "is_active",
            "is_email_verified",
            "must_change_password",
            "failed_login_attempts",
            "locked_until",
            "is_superuser",
            "groups",
            "user_permissions",
        )


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("id", "code", "name")
    search_fields = ("code", "name")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    list_display = (
        "id",
        "username",
        "email",
        "role",
        "is_active",
        "is_email_verified",
        "must_change_password",
        "failed_login_attempts",
        "locked_until",
    )
    list_filter = ("role", "is_active", "is_email_verified", "must_change_password")
    search_fields = ("username", "email")
    ordering = ("id",)

    fieldsets = (
        (None, {"fields": ("username", "email", "password")}),
        ("Role & Provenance", {"fields": ("role", "created_by")}),
        (
            "Status & Security",
            {
                "fields": (
                    "is_active",
                    "is_email_verified",
                    "must_change_password",
                    "failed_login_attempts",
                    "locked_until",
                )
            },
        ),
        (
            "Permissions",
            {"fields": ("is_superuser", "groups", "user_permissions")},
        ),
        ("Timestamps", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "email", "role", "password", "password2"),
            },
        ),
    )


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "city", "is_active", "admin")
    list_filter = ("is_active", "city")
    search_fields = ("name", "city")
    ordering = ("id",)


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "first_name",
        "last_name",
        "specialty",
        "clinic",
        "user",
    )
    list_filter = ("specialty", "clinic")
    search_fields = ("first_name", "last_name", "specialty", "user__username")
    ordering = ("id",)
