from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Clinic, ConsentRecord, Doctor, EmailToken, Pharmacy, Role, User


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


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "terms_accepted",
        "privacy_accepted",
        "accepted_at",
    )
    list_filter = ("terms_accepted", "privacy_accepted")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("accepted_at",)


@admin.register(EmailToken)
class EmailTokenAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "purpose", "created_at", "expires_at", "used_at")
    list_filter = ("purpose",)
    search_fields = ("user__username", "user__email", "token")
    readonly_fields = ("created_at", "expires_at", "used_at")


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "admin_user",
        "city",
        "phone",
        "is_active",
        "profile_completed_at",
    )
    list_filter = ("is_active", "city")
    search_fields = (
        "name",
        "city",
        "contact_email",
        "admin_user__username",
        "admin_user__email",
    )
    autocomplete_fields = ("admin_user",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Pharmacy)
class PharmacyAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "user",
        "city",
        "phone",
        "is_active",
        "profile_completed_at",
    )
    list_filter = ("is_active", "city")
    search_fields = ("name", "city", "user__username", "user__email")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "full_name",
        "user",
        "clinic",
        "specialty",
        "city",
        "consultation_fee",
        "is_active",
    )
    list_filter = ("is_active", "specialty", "city", "clinic")
    search_fields = (
        "full_name",
        "specialty",
        "city",
        "license_number",
        "user__username",
        "user__email",
        "clinic__name",
    )
    autocomplete_fields = ("user", "clinic")
    readonly_fields = ("created_at", "updated_at")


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
