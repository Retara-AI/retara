from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Clinic, Doctor, Role, RoleCode, User


@dataclass(frozen=True)
class ClinicSeedSpec:
    key: str
    admin_username: str
    admin_email: str
    admin_full_name: str
    name: str
    city: str
    address: str
    phone: str
    contact_email: str
    description: str
    is_active: bool = True
    admin_is_active: bool = True


@dataclass(frozen=True)
class DoctorSeedSpec:
    clinic_key: str
    username: str
    email: str
    full_name: str
    specialty: str
    city: str
    consultation_fee: Decimal
    license_number: str
    experience_years: int
    bio: str
    is_active: bool = True
    user_is_active: bool = True


SEED_CLINICS: tuple[ClinicSeedSpec, ...] = (
    ClinicSeedSpec(
        key="lahore_vision",
        admin_username="seed_clinic_lahore_vision",
        admin_email="admin.lahore.vision@retara.local",
        admin_full_name="Tariq Mahmood",
        name="Lahore Vision Care Center",
        city="Lahore",
        address="42-B Jail Road, Shadman, Lahore",
        phone="+92-42-5550101",
        contact_email="contact@lahorevision.retara.local",
        description=(
            "Multi-specialty ophthalmology clinic offering retinal screening, "
            "glaucoma care, and anterior-segment consultations."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="karachi_clifton",
        admin_username="seed_clinic_karachi_clifton",
        admin_email="admin.karachi.clifton@retara.local",
        admin_full_name="Sadia Rehman",
        name="Clifton Eye & Retina Clinic",
        city="Karachi",
        address="Suite 14, Block 4, Clifton, Karachi",
        phone="+92-21-5550102",
        contact_email="contact@cliftoneye.retara.local",
        description=(
            "Diagnostic and medical retina clinic serving diabetic eye "
            "screening and pediatric ophthalmology patients."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="islamabad_sight",
        admin_username="seed_clinic_islamabad_sight",
        admin_email="admin.islamabad.sight@retara.local",
        admin_full_name="Imran Qazi",
        name="Islamabad Sight Institute",
        city="Islamabad",
        address="Plot 18, Street 7, F-8 Markaz, Islamabad",
        phone="+92-51-5550103",
        contact_email="contact@islamabadsight.retara.local",
        description=(
            "Comprehensive ophthalmic institute specializing in corneal "
            "disorders, neuro-ophthalmology, and general eye exams."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="rawalpindi_margalla",
        admin_username="seed_clinic_rawalpindi_margalla",
        admin_email="admin.rawalpindi.margalla@retara.local",
        admin_full_name="Noman Abbasi",
        name="Margalla Ophthalmic Center",
        city="Rawalpindi",
        address="108 Murree Road, Saddar, Rawalpindi",
        phone="+92-51-5550104",
        contact_email="contact@margallaeye.retara.local",
        description=(
            "Eye care center focused on cataract evaluation, refractive "
            "consultations, and oculoplastic procedures."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="faisalabad_chenab",
        admin_username="seed_clinic_faisalabad_chenab",
        admin_email="admin.faisalabad.chenab@retara.local",
        admin_full_name="Shazia Parveen",
        name="Chenab Eye & Cornea Hospital",
        city="Faisalabad",
        address="25 Susan Road, Madina Town, Faisalabad",
        phone="+92-41-5550105",
        contact_email="contact@chenabeye.retara.local",
        description=(
            "Regional eye clinic supporting corneal disease management and "
            "diabetic retinopathy follow-ups."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="multan_care",
        admin_username="seed_clinic_multan_care",
        admin_email="admin.multan.care@retara.local",
        admin_full_name="Asif Gillani",
        name="Multan Retina & Glaucoma Clinic",
        city="Multan",
        address="9 Abdali Road, Multan",
        phone="+92-61-5550106",
        contact_email="contact@multanretina.retara.local",
        description=(
            "Specialized glaucoma screening and retinal consultation clinic "
            "for Southern Punjab."
        ),
        is_active=True,
        admin_is_active=True,
    ),
    ClinicSeedSpec(
        key="lahore_archived",
        admin_username="seed_clinic_lahore_archived",
        admin_email="admin.lahore.archived@retara.local",
        admin_full_name="Khalid Pervaiz",
        name="Gulberg Legacy Eye Clinic",
        city="Lahore",
        address="77 Main Boulevard, Gulberg III, Lahore",
        phone="+92-42-5550199",
        contact_email="contact@gulberglegacy.retara.local",
        description="Deactivated clinic record used to verify active-only filtering.",
        is_active=False,
        admin_is_active=False,
    ),
)


SEED_DOCTORS: tuple[DoctorSeedSpec, ...] = (
    # Active doctors (16 records across 6 cities and 9 specialties for search + pagination)
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_ayesha_raza",
        email="dr.ayesha.raza@retara.local",
        full_name="Dr. Ayesha Raza",
        specialty="Vitreoretinal Surgery",
        city="Lahore",
        consultation_fee=Decimal("3000.00"),
        license_number="PMDC-RET-1001",
        experience_years=12,
        bio="Vitreoretinal specialist focusing on diabetic retinopathy and macular disorders.",
    ),
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_bilal_siddiqui",
        email="dr.bilal.siddiqui@retara.local",
        full_name="Dr. Bilal Siddiqui",
        specialty="Glaucoma",
        city="Lahore",
        consultation_fee=Decimal("2500.00"),
        license_number="PMDC-RET-1002",
        experience_years=9,
        bio="Ophthalmologist experienced in intraocular pressure monitoring and glaucoma care.",
    ),
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_zainab_tariq",
        email="dr.zainab.tariq@retara.local",
        full_name="Dr. Zainab Tariq",
        specialty="General Ophthalmology",
        city="Lahore",
        consultation_fee=Decimal("1500.00"),
        license_number="PMDC-RET-1003",
        experience_years=6,
        bio="Comprehensive eye exams, front-eye irritation evaluation, and screening referrals.",
    ),
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_usman_farooq",
        email="dr.usman.farooq@retara.local",
        full_name="Dr. Usman Farooq",
        specialty="Cataract & Refractive Surgery",
        city="Lahore",
        consultation_fee=Decimal("2800.00"),
        license_number="PMDC-RET-1004",
        experience_years=11,
        bio="Specializes in cataract assessment and lens-related visual acuity consultations.",
    ),
    DoctorSeedSpec(
        clinic_key="karachi_clifton",
        username="seed_doc_hina_qureshi",
        email="dr.hina.qureshi@retara.local",
        full_name="Dr. Hina Qureshi",
        specialty="Medical Retina",
        city="Karachi",
        consultation_fee=Decimal("3200.00"),
        license_number="PMDC-RET-1005",
        experience_years=10,
        bio="Medical retina consultant managing diabetic eye screening follow-ups.",
    ),
    DoctorSeedSpec(
        clinic_key="karachi_clifton",
        username="seed_doc_salman_akhtar",
        email="dr.salman.akhtar@retara.local",
        full_name="Dr. Salman Akhtar",
        specialty="Vitreoretinal Surgery",
        city="Karachi",
        consultation_fee=Decimal("3500.00"),
        license_number="PMDC-RET-1006",
        experience_years=14,
        bio="Senior retinal consultant with extensive experience in complex retinal cases.",
    ),
    DoctorSeedSpec(
        clinic_key="karachi_clifton",
        username="seed_doc_mahnoor_javed",
        email="dr.mahnoor.javed@retara.local",
        full_name="Dr. Mahnoor Javed",
        specialty="Pediatric Ophthalmology",
        city="Karachi",
        consultation_fee=Decimal("2200.00"),
        license_number="PMDC-RET-1007",
        experience_years=7,
        bio="Pediatric eye specialist covering childhood vision screening and strabismus.",
    ),
    DoctorSeedSpec(
        clinic_key="karachi_clifton",
        username="seed_doc_kamran_mahmood",
        email="dr.kamran.mahmood@retara.local",
        full_name="Dr. Kamran Mahmood",
        specialty="Glaucoma",
        city="Karachi",
        consultation_fee=Decimal("2700.00"),
        license_number="PMDC-RET-1008",
        experience_years=8,
        bio="Focuses on optic nerve imaging review and long-term glaucoma management.",
    ),
    DoctorSeedSpec(
        clinic_key="islamabad_sight",
        username="seed_doc_farah_iqbal",
        email="dr.farah.iqbal@retara.local",
        full_name="Dr. Farah Iqbal",
        specialty="Cornea & External Disease",
        city="Islamabad",
        consultation_fee=Decimal("3000.00"),
        license_number="PMDC-RET-1009",
        experience_years=10,
        bio="Treats conjunctivitis, pterygium, dry eye, and corneal surface conditions.",
    ),
    DoctorSeedSpec(
        clinic_key="islamabad_sight",
        username="seed_doc_danish_nawaz",
        email="dr.danish.nawaz@retara.local",
        full_name="Dr. Danish Nawaz",
        specialty="Neuro-Ophthalmology",
        city="Islamabad",
        consultation_fee=Decimal("3400.00"),
        license_number="PMDC-RET-1010",
        experience_years=13,
        bio="Evaluates optic neuropathy and visual field abnormalities.",
    ),
    DoctorSeedSpec(
        clinic_key="islamabad_sight",
        username="seed_doc_nadia_chaudhry",
        email="dr.nadia.chaudhry@retara.local",
        full_name="Dr. Nadia Chaudhry",
        specialty="General Ophthalmology",
        city="Islamabad",
        consultation_fee=Decimal("1800.00"),
        license_number="PMDC-RET-1011",
        experience_years=5,
        bio="Primary eye-care physician for routine screenings and anterior-segment care.",
    ),
    DoctorSeedSpec(
        clinic_key="rawalpindi_margalla",
        username="seed_doc_hamza_sheikh",
        email="dr.hamza.sheikh@retara.local",
        full_name="Dr. Hamza Sheikh",
        specialty="Cataract & Refractive Surgery",
        city="Rawalpindi",
        consultation_fee=Decimal("2400.00"),
        license_number="PMDC-RET-1012",
        experience_years=9,
        bio="Consults on lens opacity, cataract grading, and refractive errors.",
    ),
    DoctorSeedSpec(
        clinic_key="rawalpindi_margalla",
        username="seed_doc_rabia_aslam",
        email="dr.rabia.aslam@retara.local",
        full_name="Dr. Rabia Aslam",
        specialty="Oculoplastics",
        city="Rawalpindi",
        consultation_fee=Decimal("2600.00"),
        license_number="PMDC-RET-1013",
        experience_years=8,
        bio="Ophthalmic specialist in eyelid, tear-duct, and orbital evaluations.",
    ),
    DoctorSeedSpec(
        clinic_key="faisalabad_chenab",
        username="seed_doc_omar_hayat",
        email="dr.omar.hayat@retara.local",
        full_name="Dr. Omar Hayat",
        specialty="Cornea & External Disease",
        city="Faisalabad",
        consultation_fee=Decimal("2000.00"),
        license_number="PMDC-RET-1014",
        experience_years=7,
        bio="Manages ocular surface inflammation, pterygium, and corneal infections.",
    ),
    DoctorSeedSpec(
        clinic_key="faisalabad_chenab",
        username="seed_doc_sanaullah_malik",
        email="dr.sanaullah.malik@retara.local",
        full_name="Dr. Sanaullah Malik",
        specialty="Medical Retina",
        city="Faisalabad",
        consultation_fee=Decimal("2300.00"),
        license_number="PMDC-RET-1015",
        experience_years=11,
        bio="Diabetic eye screening reviewer and medical retina specialist.",
    ),
    DoctorSeedSpec(
        clinic_key="multan_care",
        username="seed_doc_mariam_hassan",
        email="dr.mariam.hassan@retara.local",
        full_name="Dr. Mariam Hassan",
        specialty="Glaucoma",
        city="Multan",
        consultation_fee=Decimal("2100.00"),
        license_number="PMDC-RET-1016",
        experience_years=6,
        bio="Dedicated to early glaucoma detection and longitudinal optic disc monitoring.",
    ),
    # Inactive / excluded-from-directory records covering all inactive conditions
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_tariq_masood_inactive",
        email="dr.tariq.masood@retara.local",
        full_name="Dr. Tariq Masood",
        specialty="Vitreoretinal Surgery",
        city="Lahore",
        consultation_fee=Decimal("2900.00"),
        license_number="PMDC-RET-1017",
        experience_years=15,
        bio="Inactive doctor profile used for active-only filtering tests.",
        is_active=False,
        user_is_active=True,
    ),
    DoctorSeedSpec(
        clinic_key="lahore_vision",
        username="seed_doc_samina_yousuf_inactive_user",
        email="dr.samina.yousuf@retara.local",
        full_name="Dr. Samina Yousuf",
        specialty="General Ophthalmology",
        city="Lahore",
        consultation_fee=Decimal("1600.00"),
        license_number="PMDC-RET-1018",
        experience_years=4,
        bio="Doctor with deactivated user account for active-only filtering tests.",
        is_active=True,
        user_is_active=False,
    ),
    DoctorSeedSpec(
        clinic_key="karachi_clifton",
        username="seed_doc_adeel_khalid_inactive",
        email="dr.adeel.khalid@retara.local",
        full_name="Dr. Adeel Khalid",
        specialty="Glaucoma",
        city="Karachi",
        consultation_fee=Decimal("2500.00"),
        license_number="PMDC-RET-1019",
        experience_years=9,
        bio="Inactive doctor and user record for filtering tests.",
        is_active=False,
        user_is_active=False,
    ),
    DoctorSeedSpec(
        clinic_key="lahore_archived",
        username="seed_doc_faisal_hameed_closed_clinic",
        email="dr.faisal.hameed@retara.local",
        full_name="Dr. Faisal Hameed",
        specialty="Cataract & Refractive Surgery",
        city="Lahore",
        consultation_fee=Decimal("2200.00"),
        license_number="PMDC-RET-1020",
        experience_years=10,
        bio="Active doctor assigned to an inactive clinic for filtering tests.",
        is_active=True,
        user_is_active=True,
    ),
)


class Command(BaseCommand):
    help = (
        "Idempotently seed fictional clinics and doctors for DISC-01 search, "
        "filtering, and pagination testing (requires DEBUG=True)."
    )

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError(
                "Refusing to run seed_clinics_doctors when DEBUG is False."
            )

        clinic_admin_role = Role.objects.get(code=RoleCode.CLINIC_ADMIN)
        doctor_role = Role.objects.get(code=RoleCode.DOCTOR)

        clinics_by_key: dict[str, Clinic] = {}
        clinics_created = 0
        clinics_existing = 0
        doctors_created = 0
        doctors_existing = 0
        completed_at = timezone.now()

        with transaction.atomic():
            for spec in SEED_CLINICS:
                admin_user, _ = User.objects.get_or_create(
                    username=spec.admin_username,
                    defaults={
                        "email": spec.admin_email,
                        "full_name": spec.admin_full_name,
                        "password": make_password(None),
                        "role": clinic_admin_role,
                        "is_active": spec.admin_is_active,
                        "is_email_verified": True,
                        "must_change_password": False,
                    },
                )

                clinic, clinic_created = Clinic.objects.get_or_create(
                    admin_user=admin_user,
                    defaults={
                        "name": spec.name,
                        "city": spec.city,
                        "address": spec.address,
                        "phone": spec.phone,
                        "contact_email": spec.contact_email,
                        "description": spec.description,
                        "is_active": spec.is_active,
                        "profile_completed_at": completed_at if spec.is_active else None,
                    },
                )
                clinics_by_key[spec.key] = clinic
                if clinic_created:
                    clinics_created += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Created clinic: {clinic.name} ({clinic.city}, active={clinic.is_active})"
                        )
                    )
                else:
                    clinics_existing += 1
                    self.stdout.write(f"Already exists clinic: {clinic.name}")

            for doc_spec in SEED_DOCTORS:
                clinic = clinics_by_key[doc_spec.clinic_key]
                doc_user, _ = User.objects.get_or_create(
                    username=doc_spec.username,
                    defaults={
                        "email": doc_spec.email,
                        "full_name": doc_spec.full_name,
                        "password": make_password(None),
                        "role": doctor_role,
                        "created_by": clinic.admin_user,
                        "is_active": doc_spec.user_is_active,
                        "is_email_verified": True,
                        "must_change_password": False,
                    },
                )

                doctor, doc_created = Doctor.objects.get_or_create(
                    user=doc_user,
                    defaults={
                        "clinic": clinic,
                        "full_name": doc_spec.full_name,
                        "specialty": doc_spec.specialty,
                        "city": doc_spec.city,
                        "consultation_fee": doc_spec.consultation_fee,
                        "license_number": doc_spec.license_number,
                        "experience_years": doc_spec.experience_years,
                        "bio": doc_spec.bio,
                        "is_active": doc_spec.is_active,
                    },
                )
                if doc_created:
                    doctors_created += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Created doctor: {doctor.full_name} ({doctor.specialty}, {doctor.city}, active={doctor.is_active})"
                        )
                    )
                else:
                    doctors_existing += 1
                    self.stdout.write(f"Already exists doctor: {doctor.full_name}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed summary: clinics created={clinics_created}, existing={clinics_existing}; "
                f"doctors created={doctors_created}, existing={doctors_existing}."
            )
        )
