from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Role, RoleCode, User

DEV_PASSWORD = "dev-only-pass-123"

DEV_USERS: tuple[tuple[str, str, str], ...] = (
    ("dev_superadmin", "superadmin@retara.local", RoleCode.SUPER_ADMIN),
    ("dev_clinic", "clinic@retara.local", RoleCode.CLINIC_ADMIN),
    ("dev_doctor", "doctor@retara.local", RoleCode.DOCTOR),
    ("dev_pharmacy", "pharmacy@retara.local", RoleCode.PHARMACY_USER),
    ("dev_patient", "patient@retara.local", RoleCode.PATIENT),
)


class Command(BaseCommand):
    help = "Create one idempotent dev-only user per Retara role (requires DEBUG=True)."

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError("Refusing to run seed_dev_users when DEBUG is False.")

        for username, email, role_code in DEV_USERS:
            role = Role.objects.get(code=role_code)
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "role": role,
                    "is_active": True,
                    "is_email_verified": True,
                    "is_superuser": role_code == RoleCode.SUPER_ADMIN,
                },
            )
            if created:
                user.set_password(DEV_PASSWORD)
                user.save(update_fields=["password"])
                self.stdout.write(
                    self.style.SUCCESS(f"Created {username} ({role.name})")
                )
            else:
                self.stdout.write(f"Already exists: {username} ({role.name})")
