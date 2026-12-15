from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Clinic, Doctor, Pharmacy, Role, RoleCode, User

DEV_PASSWORD = "dev-only-pass-123"
PENDING_TEMP_PASSWORD = "Temp-Pass-123"

DEV_USERS: tuple[tuple[str, str, str, str], ...] = (
    ("dev_superadmin", "superadmin@retara.local", RoleCode.SUPER_ADMIN, "Dev Super Admin"),
    ("dev_clinic", "clinic@retara.local", RoleCode.CLINIC_ADMIN, "Dev Clinic Admin"),
    ("dev_doctor", "doctor@retara.local", RoleCode.DOCTOR, "Dr. Dev Doctor"),
    ("dev_pharmacy", "pharmacy@retara.local", RoleCode.PHARMACY_USER, "Dev Pharmacy User"),
    ("dev_patient", "patient@retara.local", RoleCode.PATIENT, "Dev Patient"),
)

PENDING_DEV_USERS: tuple[tuple[str, str, str, str], ...] = (
    ("clinic_pending", "clinic.pending@retara.local", RoleCode.CLINIC_ADMIN, "Pending Clinic Admin"),
    ("doctor_pending", "doctor.pending@retara.local", RoleCode.DOCTOR, "Dr. Pending Doctor"),
    ("pharmacy_pending", "pharmacy.pending@retara.local", RoleCode.PHARMACY_USER, "Pending Pharmacy User"),
)


class Command(BaseCommand):
    help = "Create idempotent dev-only users (and reset pending first-login users) when DEBUG=True."

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError("Refusing to run seed_dev_users when DEBUG is False.")

        seeded_users: dict[str, User] = {}
        for username, email, role_code, full_name in DEV_USERS:
            role = Role.objects.get(code=role_code)
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "full_name": full_name,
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
            seeded_users[role_code] = user

        clinic, _ = Clinic.objects.get_or_create(
            admin_user=seeded_users[RoleCode.CLINIC_ADMIN],
            defaults={
                "name": "Retara Dev Eye Clinic",
                "city": "Lahore",
                "is_active": True,
            },
        )
        Pharmacy.objects.get_or_create(
            user=seeded_users[RoleCode.PHARMACY_USER],
            defaults={
                "name": "Retara Dev Pharmacy",
                "city": "Lahore",
                "is_active": True,
            },
        )
        Doctor.objects.get_or_create(
            user=seeded_users[RoleCode.DOCTOR],
            defaults={
                "clinic": clinic,
                "full_name": seeded_users[RoleCode.DOCTOR].full_name,
                "specialty": "General Ophthalmology",
                "city": "Lahore",
                "is_active": True,
            },
        )

        pending_users: dict[str, User] = {}
        for username, email, role_code, full_name in PENDING_DEV_USERS:
            role = Role.objects.get(code=role_code)
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "full_name": full_name,
                    "role": role,
                    "is_active": True,
                    "is_email_verified": True,
                    "must_change_password": True,
                },
            )
            user.email = email
            user.full_name = full_name
            user.role = role
            user.is_active = True
            user.is_email_verified = True
            user.must_change_password = True
            user.failed_login_attempts = 0
            user.locked_until = None
            user.set_password(PENDING_TEMP_PASSWORD)
            user.save()
            verb = "Created" if created else "Reset"
            self.stdout.write(
                self.style.SUCCESS(
                    f"{verb} {username} ({role.name}, must_change_password=True)"
                )
            )
            pending_users[role_code] = user

        pending_clinic, _ = Clinic.objects.get_or_create(
            admin_user=pending_users[RoleCode.CLINIC_ADMIN],
            defaults={
                "name": "Pending Dev Eye Clinic",
                "city": "Lahore",
                "is_active": True,
            },
        )
        Pharmacy.objects.get_or_create(
            user=pending_users[RoleCode.PHARMACY_USER],
            defaults={
                "name": "Pending Dev Pharmacy",
                "city": "Lahore",
                "is_active": True,
            },
        )
        Doctor.objects.get_or_create(
            user=pending_users[RoleCode.DOCTOR],
            defaults={
                "clinic": pending_clinic,
                "full_name": pending_users[RoleCode.DOCTOR].full_name,
                "specialty": "General Ophthalmology",
                "city": "Lahore",
                "is_active": True,
            },
        )
