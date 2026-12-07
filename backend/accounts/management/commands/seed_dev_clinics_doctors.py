from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Clinic, DoctorProfile, Role, RoleCode, User

DEV_PASSWORD = "dev-only-pass-123"

# (clinic name, city)
DEV_CLINICS: tuple[tuple[str, str], ...] = (
    ("Lahore Eye Care Centre", "Lahore"),
    ("Karachi Vision Clinic", "Karachi"),
    ("Islamabad Retina Institute", "Islamabad"),
    ("Rawalpindi Eye Hospital", "Rawalpindi"),
    ("Faisalabad Sight Center", "Faisalabad"),
    ("Multan Optical Care", "Multan"),
)

# (username, email, first name, last name, specialty, clinic name)
DEV_DOCTORS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "dr_ayesha",
        "ayesha@retara.local",
        "Ayesha",
        "Khan",
        "Ophthalmology",
        "Lahore Eye Care Centre",
    ),
    (
        "dr_bilal",
        "bilal@retara.local",
        "Bilal",
        "Ahmed",
        "Retina Specialist",
        "Lahore Eye Care Centre",
    ),
    (
        "dr_hina",
        "hina@retara.local",
        "Hina",
        "Raza",
        "Glaucoma Specialist",
        "Karachi Vision Clinic",
    ),
    (
        "dr_usman",
        "usman@retara.local",
        "Usman",
        "Tariq",
        "Cornea Specialist",
        "Karachi Vision Clinic",
    ),
    (
        "dr_sana",
        "sana@retara.local",
        "Sana",
        "Malik",
        "Pediatric Ophthalmology",
        "Islamabad Retina Institute",
    ),
    (
        "dr_kamran",
        "kamran@retara.local",
        "Kamran",
        "Hussain",
        "Cataract Surgery",
        "Islamabad Retina Institute",
    ),
    (
        "dr_farah",
        "farah@retara.local",
        "Farah",
        "Nadeem",
        "Ophthalmology",
        "Rawalpindi Eye Hospital",
    ),
    (
        "dr_imran",
        "imran@retara.local",
        "Imran",
        "Sheikh",
        "Retina Specialist",
        "Rawalpindi Eye Hospital",
    ),
    (
        "dr_zoya",
        "zoya@retara.local",
        "Zoya",
        "Iqbal",
        "Ophthalmology",
        "Faisalabad Sight Center",
    ),
    (
        "dr_ali",
        "ali@retara.local",
        "Ali",
        "Raza",
        "Glaucoma Specialist",
        "Faisalabad Sight Center",
    ),
    (
        "dr_maha",
        "maha@retara.local",
        "Maha",
        "Javed",
        "Cornea Specialist",
        "Multan Optical Care",
    ),
    (
        "dr_faisal",
        "faisal@retara.local",
        "Faisal",
        "Butt",
        "Cataract Surgery",
        "Multan Optical Care",
    ),
)

# The clinic administrator created by seed_dev_users administers the first clinic.
DEV_CLINIC_ADMIN_USERNAME = "dev_clinic"


class Command(BaseCommand):
    help = (
        "Create idempotent fake clinics and doctor accounts for local development "
        "(requires DEBUG=True)."
    )

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError(
                "Refusing to run seed_dev_clinics_doctors when DEBUG is False."
            )

        clinics: dict[str, Clinic] = {}
        for name, city in DEV_CLINICS:
            clinic, created = Clinic.objects.get_or_create(
                name=name,
                defaults={"city": city, "is_active": True},
            )
            clinics[name] = clinic
            if created:
                self.stdout.write(self.style.SUCCESS(f"Created clinic {name} ({city})"))
            else:
                self.stdout.write(f"Already exists: {name} ({city})")

        self._link_dev_clinic_admin(clinics[DEV_CLINICS[0][0]])

        doctor_role = Role.objects.get(code=RoleCode.DOCTOR)
        created_count = 0
        existing_count = 0
        for username, email, first_name, last_name, specialty, clinic_name in DEV_DOCTORS:
            user, user_created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "role": doctor_role,
                    "is_active": True,
                    "is_email_verified": True,
                },
            )
            if user_created:
                user.set_password(DEV_PASSWORD)
                user.save(update_fields=["password"])
                created_count += 1
            else:
                existing_count += 1

            DoctorProfile.objects.get_or_create(
                user=user,
                defaults={
                    "clinic": clinics[clinic_name],
                    "first_name": first_name,
                    "last_name": last_name,
                    "specialty": specialty,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(DEV_CLINICS)} clinics; "
                f"doctors: {created_count} created, {existing_count} already existed."
            )
        )

    def _link_dev_clinic_admin(self, clinic: Clinic) -> None:
        if clinic.admin_id is not None:
            return
        admin = User.objects.filter(username=DEV_CLINIC_ADMIN_USERNAME).first()
        if admin is None:
            self.stdout.write(
                "Skipped linking clinic admin: run seed_dev_users first."
            )
            return
        clinic.admin = admin
        clinic.save(update_fields=["admin", "updated_at"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Linked {DEV_CLINIC_ADMIN_USERNAME} as admin of {clinic.name}."
            )
        )
