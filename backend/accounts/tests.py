from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.apps import apps
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import (
    SEEDED_ROLES,
    AuditLog,
    AvailabilitySlot,
    Clinic,
    ConsentRecord,
    Doctor,
    EmailToken,
    Pharmacy,
    Role,
    RoleCode,
    User,
)


class AuthModelAndSeedTests(APITestCase):
    def test_roles_seeded_exactly_once_and_idempotent(self) -> None:
        roles = list(Role.objects.order_by("id").values_list("code", "name"))
        self.assertEqual(roles, list(SEEDED_ROLES))

        # Running the migration seeder helper again must not duplicate rows.
        from importlib import import_module

        seed_mod = import_module("accounts.migrations.0002_seed_roles")
        seed_mod.seed_roles(apps, None)
        self.assertEqual(Role.objects.count(), len(SEEDED_ROLES))

    def test_is_staff_property_and_create_superuser(self) -> None:
        admin_user = User.objects.create_superuser(
            username="rootadmin",
            email="RootAdmin@Retara.Local",
            password="dev-only-pass-123",
        )
        patient_user = User.objects.create_user(
            username="pat1",
            email="Pat1@Retara.Local",
            password="dev-only-pass-123",
            role_code=RoleCode.PATIENT,
        )
        self.assertEqual(admin_user.email, "rootadmin@retara.local")
        self.assertTrue(admin_user.is_staff)
        self.assertFalse(patient_user.is_staff)

    def test_unique_email_ignoring_case_constraint(self) -> None:
        patient_role = Role.objects.get(code=RoleCode.PATIENT)
        User.objects.create_user(
            username="user_one",
            email="casecheck@retara.local",
            password="dev-only-pass-123",
            role_code=RoleCode.PATIENT,
        )
        # Bypass User.save() via bulk_create to test the DB UniqueConstraint(Lower("email"))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.bulk_create(
                    [
                        User(
                            username="user_two",
                            email="CASECHECK@retara.local",
                            role=patient_role,
                            password="!",
                        )
                    ]
                )

    def test_failed_login_attempts_non_negative_constraint(self) -> None:
        user = User.objects.create_user(
            username="negcheck",
            email="negcheck@retara.local",
            password="dev-only-pass-123",
            role_code=RoleCode.PATIENT,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(failed_login_attempts=-1)


class OrganizationAndDoctorModelTests(APITestCase):
    def setUp(self) -> None:
        self.password = "Str0ng-Passw0rd!"
        self.clinic_admin = User.objects.create_user(
            username="clinic_admin_1",
            email="clinic1@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.pharmacy_user = User.objects.create_user(
            username="pharmacy_user_1",
            email="pharmacy1@retara.local",
            password=self.password,
            role_code=RoleCode.PHARMACY_USER,
            is_email_verified=True,
        )
        self.doctor_user = User.objects.create_user(
            username="doctor_1",
            email="doctor1@retara.local",
            password=self.password,
            full_name="Dr. Ayesha Khan",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.patient_user = User.objects.create_user(
            username="patient_1",
            email="patient1@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )

    def test_db_table_names_match_erd(self) -> None:
        self.assertEqual(Clinic._meta.db_table, "clinic")
        self.assertEqual(Pharmacy._meta.db_table, "pharmacy")
        self.assertEqual(Doctor._meta.db_table, "doctor")

    def test_clinic_pharmacy_and_doctor_relationships_and_defaults(self) -> None:
        clinic = Clinic.objects.create(
            admin_user=self.clinic_admin,
            name="  Retara Eye Care  ",
            city="Lahore",
            contact_email="Contact@Retara.Local",
        )
        pharmacy = Pharmacy.objects.create(
            user=self.pharmacy_user,
            name="Vision Pharmacy",
            city="Lahore",
        )
        second_doctor_user = User.objects.create_user(
            username="doctor_2",
            email="doctor2@retara.local",
            password=self.password,
            full_name="Dr. Hamza Tariq",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        doctor_one = Doctor.objects.create(
            user=self.doctor_user,
            clinic=clinic,
            specialty="Retina",
            city="Lahore",
            consultation_fee=Decimal("2500.50"),
            experience_years=8,
        )
        doctor_two = Doctor.objects.create(
            user=second_doctor_user,
            clinic=clinic,
        )

        self.assertEqual(clinic.name, "Retara Eye Care")
        self.assertEqual(clinic.contact_email, "contact@retara.local")
        self.assertTrue(clinic.is_active)
        self.assertIsNone(clinic.profile_completed_at)
        self.assertEqual(self.clinic_admin.administered_clinic, clinic)

        self.assertTrue(pharmacy.is_active)
        self.assertIsNone(pharmacy.profile_completed_at)
        self.assertEqual(self.pharmacy_user.pharmacy, pharmacy)

        self.assertEqual(self.doctor_user.doctor_profile, doctor_one)
        self.assertEqual(clinic.doctors.count(), 2)
        self.assertEqual(doctor_one.consultation_fee, Decimal("2500.50"))
        self.assertEqual(doctor_one.experience_years, 8)
        self.assertTrue(doctor_one.is_active)
        self.assertEqual(doctor_two.full_name, "Dr. Hamza Tariq")
        self.assertIsNone(doctor_two.consultation_fee)
        self.assertIsNone(doctor_two.experience_years)
        self.assertEqual(doctor_two.license_number, "")

    def test_one_to_one_uniqueness_enforced_at_database(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        Pharmacy.objects.create(user=self.pharmacy_user, name="Pharmacy A")
        Doctor.objects.create(user=self.doctor_user, clinic=clinic)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Clinic.objects.bulk_create(
                    [Clinic(admin_user=self.clinic_admin, name="Duplicate Clinic")]
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Pharmacy.objects.bulk_create(
                    [Pharmacy(user=self.pharmacy_user, name="Duplicate Pharmacy")]
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Doctor.objects.bulk_create(
                    [Doctor(user=self.doctor_user, clinic=clinic)]
                )

    def test_protect_deletion_behavior(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        Pharmacy.objects.create(user=self.pharmacy_user, name="Pharmacy A")
        Doctor.objects.create(user=self.doctor_user, clinic=clinic)

        with self.assertRaises(ProtectedError):
            self.clinic_admin.delete()
        with self.assertRaises(ProtectedError):
            self.pharmacy_user.delete()
        with self.assertRaises(ProtectedError):
            self.doctor_user.delete()
        with self.assertRaises(ProtectedError):
            clinic.delete()

    def test_role_validation_on_clean_and_save(self) -> None:
        invalid_clinic = Clinic(admin_user=self.patient_user, name="Bad Clinic")
        with self.assertRaises(ValidationError) as clinic_err:
            invalid_clinic.full_clean()
        self.assertIn("admin_user", clinic_err.exception.message_dict)
        with self.assertRaises(ValidationError):
            Clinic.objects.create(admin_user=self.doctor_user, name="Bad Clinic 2")

        invalid_pharmacy = Pharmacy(user=self.clinic_admin, name="Bad Pharmacy")
        with self.assertRaises(ValidationError) as pharm_err:
            invalid_pharmacy.full_clean()
        self.assertIn("user", pharm_err.exception.message_dict)
        with self.assertRaises(ValidationError):
            Pharmacy.objects.create(user=self.patient_user, name="Bad Pharmacy 2")

        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Valid Clinic")
        invalid_doctor = Doctor(user=self.patient_user, clinic=clinic)
        with self.assertRaises(ValidationError) as doc_err:
            invalid_doctor.full_clean()
        self.assertIn("user", doc_err.exception.message_dict)
        with self.assertRaises(ValidationError):
            Doctor.objects.create(user=self.pharmacy_user, clinic=clinic)

    def test_doctor_fee_and_experience_non_negative_constraints(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        doctor = Doctor.objects.create(
            user=self.doctor_user,
            clinic=clinic,
            consultation_fee=Decimal("0.00"),
            experience_years=0,
        )
        self.assertEqual(doctor.consultation_fee, Decimal("0.00"))
        self.assertEqual(doctor.experience_years, 0)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Doctor.objects.filter(pk=doctor.pk).update(
                    consultation_fee=Decimal("-1.00")
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Doctor.objects.filter(pk=doctor.pk).update(experience_years=-1)

    def test_doctor_license_number_is_not_unique_per_erd(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        second_doctor_user = User.objects.create_user(
            username="doctor_shared_lic",
            email="doctor.shared@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
        )
        d1 = Doctor.objects.create(
            user=self.doctor_user,
            clinic=clinic,
            license_number="PMDC-12345",
        )
        d2 = Doctor.objects.create(
            user=second_doctor_user,
            clinic=clinic,
            license_number="PMDC-12345",
        )
        self.assertEqual(d1.license_number, d2.license_number)

    def test_doctor_full_name_synchronizes_atomically_with_user_full_name(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        doctor = Doctor.objects.create(user=self.doctor_user, clinic=clinic)
        self.assertEqual(doctor.full_name, "Dr. Ayesha Khan")

        self.doctor_user.full_name = "Dr. Ayesha Raza"
        self.doctor_user.save(update_fields=["full_name", "updated_at"])
        doctor.refresh_from_db()
        self.assertEqual(doctor.full_name, "Dr. Ayesha Raza")

        doctor.full_name = "Dr. A. Raza"
        doctor.save()
        self.doctor_user.refresh_from_db()
        self.assertEqual(self.doctor_user.full_name, "Dr. A. Raza")

        # Clearing Doctor.full_name falls back to canonical User.full_name.
        doctor.full_name = ""
        doctor.save()
        doctor.refresh_from_db()
        self.doctor_user.refresh_from_db()
        self.assertEqual(doctor.full_name, "Dr. A. Raza")
        self.assertEqual(self.doctor_user.full_name, "Dr. A. Raza")

        # Creating Doctor with explicit name populates an empty User.full_name.
        unnamed_doc_user = User.objects.create_user(
            username="doctor_unnamed",
            email="doctor.unnamed@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
        )
        named_doctor = Doctor.objects.create(
            user=unnamed_doc_user,
            clinic=clinic,
            full_name="Dr. Bilal Ahmed",
        )
        unnamed_doc_user.refresh_from_db()
        self.assertEqual(named_doctor.full_name, "Dr. Bilal Ahmed")
        self.assertEqual(unnamed_doc_user.full_name, "Dr. Bilal Ahmed")

    def test_entity_and_user_is_active_flags_are_independent(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        doctor = Doctor.objects.create(user=self.doctor_user, clinic=clinic)

        doctor.is_active = False
        doctor.save(update_fields=["is_active", "updated_at"])
        self.doctor_user.refresh_from_db()
        self.assertFalse(doctor.is_active)
        self.assertTrue(self.doctor_user.is_active)

        # Reactivate doctor profile, then deactivate User to prove User -> Doctor independence.
        doctor.is_active = True
        doctor.save(update_fields=["is_active", "updated_at"])
        self.doctor_user.is_active = False
        self.doctor_user.save(update_fields=["is_active", "updated_at"])
        doctor.refresh_from_db()
        self.assertFalse(self.doctor_user.is_active)
        self.assertTrue(doctor.is_active)

    def test_unrelated_user_save_does_not_query_role_or_doctor(self) -> None:
        clinic = Clinic.objects.create(admin_user=self.clinic_admin, name="Clinic A")
        Doctor.objects.create(user=self.doctor_user, clinic=clinic)

        # Load without UserManager's select_related("role") so role is uncached.
        uncached_doctor_user = User.objects.select_related(None).get(
            pk=self.doctor_user.pk
        )
        self.assertFalse(User.role.is_cached(uncached_doctor_user))

        uncached_doctor_user.last_login = timezone.now()
        with self.assertNumQueries(1):
            uncached_doctor_user.save(update_fields=["last_login"])

        self.assertFalse(User.role.is_cached(uncached_doctor_user))


class AuthApiTests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "dev-only-pass-123"
        self.user = User.objects.create_user(
            username="alice",
            email="Alice@Retara.Local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
            must_change_password=False,
        )
        self.csrf_url = reverse("auth-csrf")
        self.login_url = reverse("auth-login")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")

    def _csrf_client(self) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        resp = client.get(self.csrf_url)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf_token = client.cookies["csrftoken"].value
        return client, csrf_token

    def test_health_endpoint(self) -> None:
        resp = self.client.get(reverse("health"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json(), {"status": "ok", "service": "retara-backend"})

    def test_csrf_enforced_on_login_and_logout(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        login_resp = client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_403_FORBIDDEN)

        logout_resp = client.post(self.logout_url)
        self.assertEqual(logout_resp.status_code, status.HTTP_403_FORBIDDEN)

        authed_client, token = self._csrf_client()
        ok_login = authed_client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)

        new_token = authed_client.cookies["csrftoken"].value
        ok_logout = authed_client.post(
            self.logout_url,
            HTTP_X_CSRFTOKEN=new_token,
        )
        self.assertEqual(ok_logout.status_code, status.HTTP_204_NO_CONTENT)

    def test_login_success_and_query_count(self) -> None:
        client, token = self._csrf_client()
        # 1) SELECT user+role, 2-5) django_session create/savepoint, 6) UPDATE last_login,
        # 7-9) django_session save on response (SESSION_SAVE_EVERY_REQUEST=True)
        with self.assertNumQueries(9):
            resp = client.post(
                self.login_url,
                {"identifier": "  alice  ", "password": self.password},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("sessionid", client.cookies)
        self.assertEqual(
            resp.json(),
            {
                "user": {
                    "id": self.user.id,
                    "username": "alice",
                    "email": "alice@retara.local",
                    "full_name": "",
                    "role": "doctor",
                    "must_change_password": False,
                }
            },
        )

        # /me query count: 1) SELECT django_session, 2) SELECT user+role,
        # 3-5) UPDATE django_session + SAVEPOINT/RELEASE (sliding expiry)
        with self.assertNumQueries(5):
            me_resp = client.get(self.me_url)
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.json()["user"]["role"], "doctor")

    def test_login_by_email_any_case(self) -> None:
        client, token = self._csrf_client()
        resp = client.post(
            self.login_url,
            {"identifier": "ALICE@retara.LOCAL", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["user"]["username"], "alice")

    def test_wrong_password_and_unknown_user_return_identical_401(self) -> None:
        client, token = self._csrf_client()
        wrong_pw_resp = client.post(
            self.login_url,
            {"identifier": "alice", "password": "wrong-password"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        unknown_resp = client.post(
            self.login_url,
            {"identifier": "does_not_exist", "password": "wrong-password"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(wrong_pw_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(unknown_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(wrong_pw_resp.json(), unknown_resp.json())
        self.assertEqual(wrong_pw_resp.json()["code"], "invalid_credentials")

    def test_lockout_after_5_failures_and_expiry_reset(self) -> None:
        client, token = self._csrf_client()
        for attempt in range(4):
            resp = client.post(
                self.login_url,
                {"identifier": "alice", "password": f"bad-{attempt}"},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # 5th failure locks immediately with 423
        fifth_resp = client.post(
            self.login_url,
            {"identifier": "alice", "password": "bad-4"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(fifth_resp.status_code, status.HTTP_423_LOCKED)
        self.assertEqual(fifth_resp.json()["code"], "account_locked")
        self.assertGreater(fifth_resp.json()["retry_after_seconds"], 0)

        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 5)
        self.assertIsNotNone(self.user.locked_until)

        # Even with the correct password, locked user gets 423
        correct_while_locked = client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(correct_while_locked.status_code, status.HTTP_423_LOCKED)

        # Expire the lock and verify login succeeds & resets counter
        User.objects.filter(pk=self.user.pk).update(
            locked_until=timezone.now() - timedelta(seconds=1)
        )
        after_expiry = client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(after_expiry.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

    def test_inactive_user_correct_vs_wrong_password(self) -> None:
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        client, token = self._csrf_client()
        wrong_resp = client.post(
            self.login_url,
            {"identifier": "alice", "password": "wrong-password"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(wrong_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(wrong_resp.json()["code"], "invalid_credentials")

        correct_resp = client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(correct_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(correct_resp.json()["code"], "account_disabled")

    def test_logout_flushes_session_and_is_idempotent(self) -> None:
        client, token = self._csrf_client()
        client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(client.get(self.me_url).status_code, status.HTTP_200_OK)

        csrf_after_login = client.cookies["csrftoken"].value
        logout_resp = client.post(self.logout_url, HTTP_X_CSRFTOKEN=csrf_after_login)
        self.assertEqual(logout_resp.status_code, status.HTTP_204_NO_CONTENT)

        me_after_logout = client.get(self.me_url)
        self.assertEqual(me_after_logout.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(me_after_logout.json()["code"], "not_authenticated")

        # Calling logout again when unauthenticated still returns 204
        second_logout = client.post(
            self.logout_url,
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        self.assertEqual(second_logout.status_code, status.HTTP_204_NO_CONTENT)

    def test_expired_session_returns_401(self) -> None:
        client, token = self._csrf_client()
        client.post(
            self.login_url,
            {"identifier": "alice", "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        session_key = client.cookies["sessionid"].value
        Session.objects.filter(session_key=session_key).update(
            expire_date=timezone.now() - timedelta(minutes=1)
        )

        me_resp = client.get(self.me_url)
        self.assertEqual(me_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(me_resp.json()["code"], "not_authenticated")

    def test_login_throttle_returns_429(self) -> None:
        client, token = self._csrf_client()
        throttled_resp = None
        for idx in range(21):
            resp = client.post(
                self.login_url,
                {"identifier": f"unknown_{idx}", "password": "bad"},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
            if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                throttled_resp = resp
                break

        self.assertIsNotNone(throttled_resp)
        assert throttled_resp is not None
        self.assertEqual(throttled_resp.json()["code"], "too_many_requests")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RegistrationApiTests(APITestCase):
    register_url = reverse("auth-register")
    verify_url = reverse("auth-verify-email")
    valid_password = "Str0ng-Passw0rd!"

    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()

    def _payload(self, **overrides):
        payload = {
            "full_name": "Mehran Khan",
            "email": "new.patient@retara.local",
            "password": self.valid_password,
            "terms_accepted": True,
            "privacy_accepted": True,
        }
        payload.update(overrides)
        return payload

    def test_register_creates_patient_with_consent_and_emails_link(self) -> None:
        resp = self.client.post(self.register_url, self._payload(), format="json")

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.json()["code"], "verification_sent")

        user = User.objects.get(email="new.patient@retara.local")
        self.assertEqual(user.role.code, RoleCode.PATIENT)
        self.assertFalse(user.is_email_verified)

        consent = ConsentRecord.objects.get(user=user)
        self.assertTrue(consent.terms_accepted)
        self.assertTrue(consent.privacy_accepted)

        token = EmailToken.objects.get(user=user)
        self.assertEqual(token.purpose, EmailToken.Purpose.VERIFY)
        self.assertTrue(token.is_valid)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("verify-email?token=", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, ["new.patient@retara.local"])

    def test_register_persists_the_name_the_user_typed(self) -> None:
        resp = self.client.post(
            self.register_url,
            self._payload(full_name="  Mehran Khan  "),
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="new.patient@retara.local")
        # Trimmed and actually stored, not just used once in the email greeting.
        self.assertEqual(user.full_name, "Mehran Khan")

    def test_me_endpoint_returns_full_name(self) -> None:
        user = User.objects.create_user(
            username="named.patient",
            email="named.patient@retara.local",
            password=self.valid_password,
            role_code=RoleCode.PATIENT,
            full_name="Ayesha Ahmed",
            is_email_verified=True,
        )
        self.client.force_authenticate(user=user)

        resp = self.client.get(reverse("auth-me"))

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["user"]["full_name"], "Ayesha Ahmed")

    def test_accounts_without_a_name_serialize_as_blank_not_null(self) -> None:
        # Seeded dev accounts were created before this column existed; blank
        # (never None) so serializing them can never blow up on a missing value.
        user = User.objects.create_user(
            username="legacy.patient",
            email="legacy.patient@retara.local",
            password=self.valid_password,
            role_code=RoleCode.PATIENT,
        )

        self.assertEqual(user.full_name, "")
        self.assertIsNotNone(user.full_name)

    def test_register_rejects_missing_consent(self) -> None:
        resp = self.client.post(
            self.register_url,
            self._payload(privacy_accepted=False),
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "consent_required")
        self.assertFalse(User.objects.filter(email="new.patient@retara.local").exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_register_rejects_duplicate_email_any_case(self) -> None:
        User.objects.create_user(
            username="existing",
            email="new.patient@retara.local",
            password=self.valid_password,
            role_code=RoleCode.PATIENT,
        )

        resp = self.client.post(
            self.register_url,
            self._payload(email="NEW.Patient@Retara.Local"),
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "email_taken")
        self.assertEqual(User.objects.filter(email__iexact="new.patient@retara.local").count(), 1)

    def test_register_rejects_weak_password(self) -> None:
        resp = self.client.post(
            self.register_url,
            self._payload(password="short1!"),
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "weak_password")

    def test_verify_email_activates_account_and_token_is_single_use(self) -> None:
        self.client.post(self.register_url, self._payload(), format="json")
        token = EmailToken.objects.get(user__email="new.patient@retara.local")

        resp = self.client.get(f"{self.verify_url}?token={token.token}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["code"], "email_verified")

        user = User.objects.get(email="new.patient@retara.local")
        self.assertTrue(user.is_email_verified)

        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)

        second = self.client.get(f"{self.verify_url}?token={token.token}")
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(second.json()["code"], "token_used")

    def test_verify_email_rejects_expired_token(self) -> None:
        self.client.post(self.register_url, self._payload(), format="json")
        token = EmailToken.objects.get(user__email="new.patient@retara.local")
        EmailToken.objects.filter(pk=token.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        resp = self.client.get(f"{self.verify_url}?token={token.token}")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "expired_token")
        self.assertFalse(
            User.objects.get(email="new.patient@retara.local").is_email_verified
        )

    def test_unverified_patient_cannot_login(self) -> None:
        self.client.post(self.register_url, self._payload(), format="json")

        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.get(reverse("auth-csrf"))
        csrf_token = csrf_client.cookies["csrftoken"].value
        resp = csrf_client.post(
            reverse("auth-login"),
            {"identifier": "new.patient@retara.local", "password": self.valid_password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "email_not_verified")
        self.assertNotIn("sessionid", csrf_client.cookies)


class RoleAccessTests(APITestCase):
    ROLE_WORKSPACES = {
        RoleCode.SUPER_ADMIN: "super-admin",
        RoleCode.CLINIC_ADMIN: "clinic-admin",
        RoleCode.DOCTOR: "doctor",
        RoleCode.PHARMACY_USER: "pharmacy",
        RoleCode.PATIENT: "patient",
    }

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.users = {}
        for role_code in self.ROLE_WORKSPACES:
            self.users[role_code] = User.objects.create_user(
                username=f"user_{role_code}",
                email=f"{role_code}@retara.local",
                password=self.password,
                role_code=role_code,
                is_email_verified=True,
                must_change_password=False,
            )

    def _workspace_url(self, slug: str) -> str:
        return reverse(f"workspace-{slug}")

    def test_each_role_can_only_access_its_own_workspace(self) -> None:
        for role_code, own_slug in self.ROLE_WORKSPACES.items():
            user = self.users[role_code]
            self.client.force_authenticate(user=user)

            own = self.client.get(self._workspace_url(own_slug))
            self.assertEqual(own.status_code, status.HTTP_200_OK)
            self.assertEqual(own.json()["workspace"]["slug"], own_slug)
            self.assertEqual(own.json()["workspace"]["role"], role_code)

            for other_slug in self.ROLE_WORKSPACES.values():
                if other_slug == own_slug:
                    continue
                denied = self.client.get(self._workspace_url(other_slug))
                self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(denied.json()["code"], "forbidden")

    def test_anonymous_workspace_request_returns_401(self) -> None:
        resp = self.client.get(self._workspace_url("patient"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_workspace_navigation_uses_exact_role_labels(self) -> None:
        expected_labels = {
            RoleCode.SUPER_ADMIN: "Super Admin",
            RoleCode.CLINIC_ADMIN: "Clinic Administrator",
            RoleCode.DOCTOR: "Doctor",
            RoleCode.PHARMACY_USER: "Pharmacy User",
            RoleCode.PATIENT: "Patient",
        }

        for role_code, own_slug in self.ROLE_WORKSPACES.items():
            self.client.force_authenticate(user=self.users[role_code])
            resp = self.client.get(self._workspace_url(own_slug))
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(
                resp.json()["workspace"]["role_label"],
                expected_labels[role_code],
            )


class WorkspaceSummaryTests(APITestCase):
    """The workspace summary must be served by the API, not hard-coded in the UI."""

    ROLE_WORKSPACES = {
        RoleCode.SUPER_ADMIN: "super-admin",
        RoleCode.CLINIC_ADMIN: "clinic-admin",
        RoleCode.DOCTOR: "doctor",
        RoleCode.PHARMACY_USER: "pharmacy",
        RoleCode.PATIENT: "patient",
    }

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.users = {}
        for role_code in self.ROLE_WORKSPACES:
            self.users[role_code] = User.objects.create_user(
                username=f"summary_{role_code}",
                email=f"summary.{role_code}@retara.local",
                password=self.password,
                role_code=role_code,
                is_email_verified=True,
                must_change_password=False,
            )

    def _summary(self, role_code: str) -> list[dict]:
        self.client.force_authenticate(user=self.users[role_code])
        resp = self.client.get(reverse(f"workspace-{self.ROLE_WORKSPACES[role_code]}"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return resp.json()["workspace"]["summary"]

    def test_every_role_returns_three_summary_cards(self) -> None:
        for role_code in self.ROLE_WORKSPACES:
            summary = self._summary(role_code)
            self.assertEqual(len(summary), 3, role_code)
            for card in summary:
                self.assertIn(card["status"], ("live", "planned"))
                self.assertTrue(card["key"])
                self.assertTrue(card["label"])
                self.assertTrue(card["caption"])
                if card["status"] == "planned":
                    # Planned cards must not claim a number that does not exist.
                    self.assertIsNone(card["value"], card["key"])
                else:
                    self.assertIsNotNone(card["value"], card["key"])

    def test_super_admin_active_users_is_a_real_database_count(self) -> None:
        summary = {card["key"]: card for card in self._summary(RoleCode.SUPER_ADMIN)}
        card = summary["active_users"]

        self.assertEqual(card["status"], "live")
        expected = User.objects.filter(is_active=True).count()
        self.assertEqual(card["value"], str(expected))

        # The value must move when the underlying data moves.
        User.objects.create_user(
            username="summary_late_joiner",
            email="summary.late@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
        )
        refreshed = {c["key"]: c for c in self._summary(RoleCode.SUPER_ADMIN)}
        self.assertEqual(
            refreshed["active_users"]["value"],
            str(User.objects.filter(is_active=True).count()),
        )
        self.assertNotEqual(refreshed["active_users"]["value"], card["value"])

    def test_planned_cards_never_show_a_fake_zero(self) -> None:
        for role_code in self.ROLE_WORKSPACES:
            for card in self._summary(role_code):
                if card["status"] == "planned":
                    self.assertNotEqual(card["value"], "0", card["key"])
                    self.assertNotEqual(card["value"], 0, card["key"])


class CsrfTrustedOriginTests(APITestCase):
    """Login must work from every origin the app is actually opened from.

    Regression: `CSRF_TRUSTED_ORIGINS` only listed `http://localhost:3000`, so
    opening the app at `http://127.0.0.1:3000` made every POST (login, register,
    logout) fail with 403 `forbidden`. The UI labelled that 403 "Account
    disabled", so all five demo accounts looked broken at once.
    """

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.user = User.objects.create_user(
            username="csrf_origin_patient",
            email="csrf.origin@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        # enforce_csrf_checks makes the client behave like a real browser.
        self.client = APIClient(enforce_csrf_checks=True)

    def _login(self, origin: str | None):
        csrf = self.client.get("/api/auth/csrf/")
        self.assertEqual(csrf.status_code, status.HTTP_204_NO_CONTENT)
        headers = {"HTTP_X_CSRFTOKEN": self.client.cookies["csrftoken"].value}
        if origin is not None:
            headers["HTTP_ORIGIN"] = origin
        return self.client.post(
            "/api/auth/login/",
            {"identifier": self.user.username, "password": self.password},
            format="json",
            **headers,
        )

    def test_login_succeeds_from_both_loopback_origins(self) -> None:
        for origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
            with self.subTest(origin=origin):
                response = self._login(origin)
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_still_rejected_from_an_untrusted_origin(self) -> None:
        response = self._login("http://evil.example.com")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.json()["code"], "forbidden")

    def test_trusted_origin_settings_cover_both_loopbacks(self) -> None:
        from django.conf import settings

        self.assertIn("http://localhost:3000", settings.CSRF_TRUSTED_ORIGINS)
        self.assertIn("http://127.0.0.1:3000", settings.CSRF_TRUSTED_ORIGINS)


class PasswordResetTests(APITestCase):
    """Forgot-password flow: POST /api/auth/password-reset/ then /confirm/."""

    def setUp(self) -> None:
        cache.clear()
        self.old_password = "Old-Passw0rd!123"
        self.new_password = "New-Passw0rd!456"
        self.user = User.objects.create_user(
            username="reset_patient",
            email="reset.patient@retara.local",
            password=self.old_password,
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.request_url = reverse("auth-password-reset")
        self.confirm_url = reverse("auth-password-reset-confirm")

    def _client(self) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        resp = client.get(reverse("auth-csrf"))
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        return client, client.cookies["csrftoken"].value

    def _request_reset(self, client: APIClient, csrf: str, email: str):
        return client.post(
            self.request_url,
            {"email": email},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

    def _confirm(self, client: APIClient, csrf: str, token: str, password: str):
        return client.post(
            self.confirm_url,
            {"token": token, "password": password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

    def _emailed_token(self) -> str:
        self.assertEqual(len(mail.outbox), 1)
        return mail.outbox[0].body.split("token=", 1)[1].split("\n", 1)[0].strip()

    def test_known_and_unknown_email_get_the_same_answer(self) -> None:
        client, csrf = self._client()
        known = self._request_reset(client, csrf, self.user.email)
        unknown = self._request_reset(client, csrf, "nobody-here@retara.local")

        self.assertEqual(known.status_code, status.HTTP_200_OK)
        self.assertEqual(unknown.status_code, status.HTTP_200_OK)
        # Byte-identical so the endpoint cannot be used to enumerate accounts.
        self.assertEqual(known.json(), unknown.json())

        # Only the registered account is mailed, and only once.
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

    def test_full_flow_changes_password_and_signs_in(self) -> None:
        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        reset_token = self._emailed_token()

        confirm = self._confirm(client, csrf, reset_token, self.new_password)
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm.json()["code"], "password_reset")

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertFalse(self.user.check_password(self.old_password))

        login = client.post(
            reverse("auth-login"),
            {"identifier": self.user.username, "password": self.new_password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)

        # Django rotates the CSRF secret on login, so re-read the cookie the way
        # a browser would before the next POST.
        csrf = client.cookies["csrftoken"].value

        # Single use: replaying the same link must fail.
        replay = self._confirm(client, csrf, reset_token, "Another-Passw0rd!789")
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(replay.json()["code"], "token_used")

    def test_only_the_newest_link_works(self) -> None:
        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        first = self._emailed_token()

        mail.outbox.clear()
        self._request_reset(client, csrf, self.user.email)
        second = self._emailed_token()
        self.assertNotEqual(first, second)

        stale = self._confirm(client, csrf, first, self.new_password)
        self.assertEqual(stale.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(stale.json()["code"], "invalid_token")

        fresh = self._confirm(client, csrf, second, self.new_password)
        self.assertEqual(fresh.status_code, status.HTTP_200_OK)

    def test_expired_link_is_rejected(self) -> None:
        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        reset_token = self._emailed_token()

        EmailToken.objects.filter(
            purpose=EmailToken.Purpose.PASSWORD_RESET
        ).update(expires_at=timezone.now() - timedelta(minutes=1))

        response = self._confirm(client, csrf, reset_token, self.new_password)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "expired_token")

    def test_unknown_token_is_rejected(self) -> None:
        client, csrf = self._client()
        response = self._confirm(client, csrf, "not-a-real-token", self.new_password)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid_token")

    def test_weak_password_is_rejected_and_password_unchanged(self) -> None:
        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        reset_token = self._emailed_token()

        response = self._confirm(client, csrf, reset_token, "short1!")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "weak_password")

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old_password))

    def test_reset_clears_a_login_lockout(self) -> None:
        self.user.failed_login_attempts = 5
        self.user.locked_until = timezone.now() + timedelta(minutes=10)
        self.user.save(update_fields=["failed_login_attempts", "locked_until"])

        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        reset_token = self._emailed_token()
        self._confirm(client, csrf, reset_token, self.new_password)

        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)


class SeedDevUsersCommandTests(APITestCase):
    @override_settings(DEBUG=True)
    def test_seed_dev_users_idempotent_in_debug(self) -> None:
        out = StringIO()
        call_command("seed_dev_users", stdout=out)
        self.assertEqual(User.objects.count(), 5)

        # Second run stays idempotent
        call_command("seed_dev_users", stdout=StringIO())
        self.assertEqual(User.objects.count(), 5)

    @override_settings(DEBUG=False)
    def test_seed_dev_users_refuses_when_debug_false(self) -> None:
        with self.assertRaises(CommandError):
            call_command("seed_dev_users")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SuperAdminAccountCreateTests(APITestCase):
    url = reverse("admin-account-create")

    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "Str0ng-Passw0rd!"
        self.super_admin = User.objects.create_user(
            username="superadmin_actor",
            email="superadmin.actor@retara.local",
            password=self.password,
            role_code=RoleCode.SUPER_ADMIN,
            is_email_verified=True,
        )

    def _logged_in_super_admin_client(self) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get(reverse("auth-csrf"))
        self.assertEqual(csrf_resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf_token = client.cookies["csrftoken"].value
        login_resp = client.post(
            reverse("auth-login"),
            {"identifier": self.super_admin.username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        return client, client.cookies["csrftoken"].value

    def _extract_temp_password(self, body: str) -> str:
        for line in body.splitlines():
            if line.startswith("Temporary password: "):
                return line.split("Temporary password: ", 1)[1].strip()
        self.fail("Temporary password line missing from credential email.")

    def test_super_admin_creates_clinic_admin_and_emails_credentials(self) -> None:
        from .serializers import check_password_strength

        client, csrf = self._logged_in_super_admin_client()
        resp = client.post(
            self.url,
            {
                "email": "  Clinic.Admin@Retara.Local  ",
                "username": "  lahore_eye_clinic  ",
                "role": "clinic_admin",
                "full_name": "  Dr. Tariq Mahmood  ",
                "name": "  Lahore Eye Clinic  ",
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        body = resp.json()
        self.assertEqual(body["code"], "account_created")
        self.assertEqual(body["user"]["username"], "lahore_eye_clinic")
        self.assertEqual(body["user"]["email"], "clinic.admin@retara.local")
        self.assertEqual(body["user"]["full_name"], "Dr. Tariq Mahmood")
        self.assertEqual(body["user"]["role"], RoleCode.CLINIC_ADMIN)
        self.assertTrue(body["user"]["must_change_password"])
        self.assertNotIn("password", body["user"])
        self.assertEqual(body["organization"]["type"], "clinic")
        self.assertEqual(body["organization"]["name"], "Lahore Eye Clinic")
        self.assertTrue(body["organization"]["is_active"])

        created_user = User.objects.get(email="clinic.admin@retara.local")
        self.assertEqual(created_user.created_by_id, self.super_admin.id)
        self.assertTrue(created_user.is_active)
        self.assertTrue(created_user.is_email_verified)
        self.assertTrue(created_user.must_change_password)

        clinic = Clinic.objects.get(admin_user=created_user)
        self.assertEqual(clinic.id, body["organization"]["id"])
        self.assertEqual(clinic.name, "Lahore Eye Clinic")
        self.assertTrue(clinic.is_active)
        self.assertIsNone(clinic.profile_completed_at)

        self.assertEqual(len(mail.outbox), 1)
        email_msg = mail.outbox[0]
        self.assertEqual(email_msg.to, ["clinic.admin@retara.local"])
        self.assertIn("Clinic Administrator", email_msg.body)
        self.assertIn("Username: lahore_eye_clinic", email_msg.body)
        self.assertIn("Email: clinic.admin@retara.local", email_msg.body)
        self.assertIn("/login", email_msg.body)

        temp_password = self._extract_temp_password(email_msg.body)
        check_password_strength(temp_password)
        self.assertTrue(created_user.check_password(temp_password))

        # Verify the newly created Clinic Administrator can sign in with emailed credentials.
        clinic_client = APIClient(enforce_csrf_checks=True)
        clinic_client.get(reverse("auth-csrf"))
        login_resp = clinic_client.post(
            reverse("auth-login"),
            {"identifier": "lahore_eye_clinic", "password": temp_password},
            format="json",
            HTTP_X_CSRFTOKEN=clinic_client.cookies["csrftoken"].value,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(login_resp.json()["user"]["must_change_password"])

        audit_entry = AuditLog.objects.get(
            action=AuditLog.Action.ACCOUNT_CREATED,
            entity_type="user",
            entity_id=created_user.id,
        )
        self.assertEqual(audit_entry.actor_user_id, self.super_admin.id)
        self.assertEqual(audit_entry.ip_address, "127.0.0.1")
        self.assertEqual(
            audit_entry.changes,
            {
                "username": "lahore_eye_clinic",
                "email": "clinic.admin@retara.local",
                "role": RoleCode.CLINIC_ADMIN,
                "organization_type": "clinic",
                "organization_id": clinic.id,
                "organization_name": "Lahore Eye Clinic",
                "must_change_password": True,
            },
        )
        self.assertNotIn(temp_password, repr(audit_entry.changes))
        self.assertNotIn("password", audit_entry.changes)

    def test_super_admin_creates_pharmacy_user_without_optional_fields(self) -> None:
        client, csrf = self._logged_in_super_admin_client()
        resp = client.post(
            self.url,
            {
                "email": "pharmacy.branch@retara.local",
                "username": "city_pharmacy",
                "role": "pharmacy_user",
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        body = resp.json()
        self.assertEqual(body["user"]["role"], RoleCode.PHARMACY_USER)
        self.assertEqual(body["organization"]["type"], "pharmacy")
        self.assertEqual(body["organization"]["name"], "")

        created_user = User.objects.get(username="city_pharmacy")
        self.assertEqual(created_user.created_by_id, self.super_admin.id)
        self.assertTrue(created_user.is_active)
        self.assertTrue(created_user.is_email_verified)
        self.assertTrue(created_user.must_change_password)

        pharmacy = Pharmacy.objects.get(user=created_user)
        self.assertEqual(pharmacy.id, body["organization"]["id"])
        self.assertTrue(pharmacy.is_active)
        self.assertIsNone(pharmacy.profile_completed_at)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["pharmacy.branch@retara.local"])
        self.assertIn("Pharmacy User", mail.outbox[0].body)
        temp_password = self._extract_temp_password(mail.outbox[0].body)
        self.assertTrue(created_user.check_password(temp_password))

        audit_entry = AuditLog.objects.get(
            action=AuditLog.Action.ACCOUNT_CREATED,
            entity_type="user",
            entity_id=created_user.id,
        )
        self.assertEqual(audit_entry.actor_user_id, self.super_admin.id)
        self.assertEqual(audit_entry.changes["role"], RoleCode.PHARMACY_USER)
        self.assertEqual(audit_entry.changes["organization_type"], "pharmacy")
        self.assertEqual(audit_entry.changes["organization_id"], pharmacy.id)
        self.assertNotIn(temp_password, repr(audit_entry.changes))
        self.assertNotIn("password", audit_entry.changes)

    def test_unauthenticated_request_returns_401(self) -> None:
        resp = self.client.post(
            self.url,
            {
                "email": "anon@retara.local",
                "username": "anon_clinic",
                "role": "clinic_admin",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(resp.json()["code"], "not_authenticated")
        self.assertFalse(User.objects.filter(email="anon@retara.local").exists())
        self.assertEqual(Clinic.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_non_super_admin_roles_return_403(self) -> None:
        forbidden_roles = (
            RoleCode.CLINIC_ADMIN,
            RoleCode.DOCTOR,
            RoleCode.PHARMACY_USER,
            RoleCode.PATIENT,
        )
        for role_code in forbidden_roles:
            with self.subTest(role=role_code):
                actor = User.objects.create_user(
                    username=f"non_sa_{role_code}",
                    email=f"non.sa.{role_code}@retara.local",
                    password=self.password,
                    role_code=role_code,
                    is_email_verified=True,
                )
                self.client.force_authenticate(user=actor)
                resp = self.client.post(
                    self.url,
                    {
                        "email": f"target.{role_code}@retara.local",
                        "username": f"target_{role_code}",
                        "role": "clinic_admin",
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "forbidden")
                self.assertFalse(
                    User.objects.filter(username=f"target_{role_code}").exists()
                )
        self.assertEqual(Clinic.objects.count(), 0)
        self.assertEqual(Pharmacy.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_disallowed_and_unknown_roles_return_400(self) -> None:
        self.client.force_authenticate(user=self.super_admin)
        for bad_role in (
            RoleCode.SUPER_ADMIN,
            RoleCode.DOCTOR,
            RoleCode.PATIENT,
            "unknown_role",
        ):
            with self.subTest(role=bad_role):
                resp = self.client.post(
                    self.url,
                    {
                        "email": f"bad.{bad_role}@retara.local",
                        "username": f"bad_{bad_role}",
                        "role": bad_role,
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(resp.json()["code"], "invalid_role")
                self.assertFalse(
                    User.objects.filter(username=f"bad_{bad_role}").exists()
                )
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_duplicate_email_case_insensitive_rejected_without_orphans(self) -> None:
        User.objects.create_user(
            username="existing_org_user",
            email="existing.org@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
        )
        self.client.force_authenticate(user=self.super_admin)

        resp = self.client.post(
            self.url,
            {
                "email": "EXISTING.Org@Retara.Local",
                "username": "fresh_clinic_username",
                "role": "clinic_admin",
            },
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "email_taken")
        self.assertFalse(User.objects.filter(username="fresh_clinic_username").exists())
        self.assertEqual(Clinic.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_duplicate_username_rejected_without_orphans(self) -> None:
        User.objects.create_user(
            username="taken_org_username",
            email="taken.org@retara.local",
            password=self.password,
            role_code=RoleCode.PHARMACY_USER,
        )
        self.client.force_authenticate(user=self.super_admin)

        resp = self.client.post(
            self.url,
            {
                "email": "fresh.pharmacy@retara.local",
                "username": "  taken_org_username  ",
                "role": "pharmacy_user",
            },
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "username_taken")
        self.assertFalse(
            User.objects.filter(email="fresh.pharmacy@retara.local").exists()
        )
        self.assertEqual(Pharmacy.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_dispatch_failure_rolls_back_user_and_organization(self) -> None:
        self.client.force_authenticate(user=self.super_admin)
        initial_user_count = User.objects.count()

        with patch("accounts.views.send_mail", side_effect=RuntimeError("SMTP down")):
            clinic_resp = self.client.post(
                self.url,
                {
                    "email": "rollback.clinic@retara.local",
                    "username": "rollback_clinic",
                    "role": "clinic_admin",
                },
                format="json",
            )
            pharmacy_resp = self.client.post(
                self.url,
                {
                    "email": "rollback.pharmacy@retara.local",
                    "username": "rollback_pharmacy",
                    "role": "pharmacy_user",
                },
                format="json",
            )

        self.assertEqual(clinic_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(clinic_resp.json()["code"], "email_delivery_failed")
        self.assertEqual(pharmacy_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(pharmacy_resp.json()["code"], "email_delivery_failed")

        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertEqual(Clinic.objects.count(), 0)
        self.assertEqual(Pharmacy.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)


class AuditLogModelTests(APITestCase):
    def test_audit_log_table_name_immutable_admin_and_set_null_actor(self) -> None:
        from django.contrib.admin.sites import site
        from django.test import RequestFactory

        self.assertEqual(AuditLog._meta.db_table, "audit_log")

        actor = User.objects.create_user(
            username="audit_actor",
            email="audit.actor@retara.local",
            password="Str0ng-Passw0rd!",
            role_code=RoleCode.PATIENT,
        )
        entry = AuditLog.objects.create(
            actor_user=actor,
            action=AuditLog.Action.ACCOUNT_CREATED,
            entity_type="user",
            entity_id=99,
            ip_address="2001:db8::1",
            changes={"username": "example"},
        )
        self.assertEqual(entry.ip_address, "2001:db8::1")
        self.assertEqual(entry.changes, {"username": "example"})

        actor.delete()
        entry.refresh_from_db()
        self.assertIsNone(entry.actor_user)

        admin_instance = site._registry[AuditLog]
        req = RequestFactory().get("/admin/")
        req.user = User.objects.create_superuser(
            username="audit_admin_check",
            email="audit.admin@retara.local",
            password="Str0ng-Passw0rd!",
        )
        self.assertFalse(admin_instance.has_add_permission(req))
        self.assertFalse(admin_instance.has_change_permission(req, entry))
        self.assertFalse(admin_instance.has_delete_permission(req, entry))


class DoctorProfileApiTests(APITestCase):
    me_profile_url = reverse("doctor-me-profile")
    list_url = reverse("doctor-list")

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.clinic_admin = User.objects.create_user(
            username="doc_clinic_admin",
            email="doc.clinic@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic = Clinic.objects.create(
            admin_user=self.clinic_admin,
            name="Lahore Retina Institute",
            city="Lahore",
        )
        self.doctor_user = User.objects.create_user(
            username="doc_profile_user",
            email="doc.profile@retara.local",
            password=self.password,
            full_name="Dr. Sara Malik",
            role_code=RoleCode.DOCTOR,
            created_by=self.clinic_admin,
            is_email_verified=True,
        )
        self.doctor = Doctor.objects.create(
            user=self.doctor_user,
            clinic=self.clinic,
            specialty="General Ophthalmology",
            city="Lahore",
            consultation_fee=Decimal("1500.00"),
            is_active=True,
        )

    def test_doctor_can_get_and_patch_own_profile_with_availability(self) -> None:
        self.client.force_authenticate(user=self.doctor_user)

        get_resp = self.client.get(self.me_profile_url)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.json()["doctor"]["full_name"], "Dr. Sara Malik")
        self.assertEqual(get_resp.json()["doctor"]["clinic_name"], "Lahore Retina Institute")
        self.assertEqual(get_resp.json()["doctor"]["availability"], [])

        patch_resp = self.client.patch(
            self.me_profile_url,
            {
                "full_name": "  Dr. Sara M. Khan  ",
                "specialty": "  Vitreoretinal Surgery  ",
                "city": "  Karachi  ",
                "fee": "3200.50",
                "license_number": "PMDC-99881",
                "experience_years": 9,
                "bio": "Retina and diabetic eye care specialist.",
                "availability": [
                    {
                        "slot_start": "2026-12-20T09:00:00Z",
                        "slot_end": "2026-12-20T09:30:00Z",
                    },
                    {
                        "slot_start": "2026-12-20T10:00:00Z",
                        "slot_end": "2026-12-20T10:30:00Z",
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        body = patch_resp.json()["doctor"]
        self.assertEqual(body["full_name"], "Dr. Sara M. Khan")
        self.assertEqual(body["specialty"], "Vitreoretinal Surgery")
        self.assertEqual(body["city"], "Karachi")
        self.assertEqual(body["consultation_fee"], "3200.50")
        self.assertEqual(body["fee"], "3200.50")
        self.assertEqual(body["license_number"], "PMDC-99881")
        self.assertEqual(body["experience_years"], 9)
        self.assertEqual(len(body["availability"]), 2)

        self.doctor.refresh_from_db()
        self.doctor_user.refresh_from_db()
        self.assertEqual(self.doctor.full_name, "Dr. Sara M. Khan")
        self.assertEqual(self.doctor_user.full_name, "Dr. Sara M. Khan")
        self.assertEqual(self.doctor.specialty, "Vitreoretinal Surgery")
        self.assertEqual(self.doctor.city, "Karachi")
        self.assertEqual(self.doctor.consultation_fee, Decimal("3200.50"))
        self.assertEqual(AvailabilitySlot.objects.filter(doctor=self.doctor).count(), 2)

        # Updating specialty alone preserves existing availability slots.
        second_patch = self.client.patch(
            self.me_profile_url,
            {"specialty": "Medical Retina"},
            format="json",
        )
        self.assertEqual(second_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(len(second_patch.json()["doctor"]["availability"]), 2)

    def test_doctor_profile_resolves_when_created_by_clinic_admin_without_profile_row(
        self,
    ) -> None:
        fresh_doc_user = User.objects.create_user(
            username="fresh_doc",
            email="fresh.doc@retara.local",
            password=self.password,
            full_name="Dr. Fresh",
            role_code=RoleCode.DOCTOR,
            created_by=self.clinic_admin,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=fresh_doc_user)
        resp = self.client.get(self.me_profile_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["doctor"]["clinic_id"], self.clinic.id)
        self.assertTrue(Doctor.objects.filter(user=fresh_doc_user).exists())

    def test_doctor_cannot_hijack_clinic_id(self) -> None:
        other_admin = User.objects.create_user(
            username="other_clinic_admin",
            email="other.clinic@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
        )
        other_clinic = Clinic.objects.create(admin_user=other_admin, name="Other Clinic")

        self.client.force_authenticate(user=self.doctor_user)
        resp = self.client.patch(
            self.me_profile_url,
            {"clinic_id": other_clinic.id, "city": "Islamabad"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.clinic_id, self.clinic.id)
        self.assertEqual(self.doctor.city, "Islamabad")

    def test_doctor_profile_validation_errors(self) -> None:
        self.client.force_authenticate(user=self.doctor_user)

        neg_fee = self.client.patch(
            self.me_profile_url,
            {"consultation_fee": "-10.00"},
            format="json",
        )
        self.assertEqual(neg_fee.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(neg_fee.json()["code"], "validation_error")

        bad_range = self.client.patch(
            self.me_profile_url,
            {
                "availability": [
                    {
                        "slot_start": "2026-12-20T10:00:00Z",
                        "slot_end": "2026-12-20T09:00:00Z",
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(bad_range.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(bad_range.json()["code"], "invalid_availability")

        overlap = self.client.patch(
            self.me_profile_url,
            {
                "availability": [
                    {
                        "slot_start": "2026-12-20T09:00:00Z",
                        "slot_end": "2026-12-20T10:00:00Z",
                    },
                    {
                        "slot_start": "2026-12-20T09:30:00Z",
                        "slot_end": "2026-12-20T10:30:00Z",
                    },
                ]
            },
            format="json",
        )
        self.assertEqual(overlap.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(overlap.json()["code"], "overlapping_availability")

        oversized = self.client.patch(
            self.me_profile_url,
            {"specialty": "x" * 101},
            format="json",
        )
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(oversized.json()["code"], "validation_error")

    def test_doctor_profile_authorization_enforcement(self) -> None:
        anon_get = self.client.get(self.me_profile_url)
        self.assertEqual(anon_get.status_code, status.HTTP_401_UNAUTHORIZED)
        anon_patch = self.client.patch(self.me_profile_url, {"city": "Lahore"}, format="json")
        self.assertEqual(anon_patch.status_code, status.HTTP_401_UNAUTHORIZED)

        for role_code in (
            RoleCode.PATIENT,
            RoleCode.CLINIC_ADMIN,
            RoleCode.PHARMACY_USER,
            RoleCode.SUPER_ADMIN,
        ):
            with self.subTest(role=role_code):
                actor = User.objects.create_user(
                    username=f"not_doc_{role_code}",
                    email=f"not.doc.{role_code}@retara.local",
                    password=self.password,
                    role_code=role_code,
                    is_email_verified=True,
                )
                self.client.force_authenticate(user=actor)
                self.assertEqual(
                    self.client.get(self.me_profile_url).status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                self.assertEqual(
                    self.client.patch(
                        self.me_profile_url, {"city": "Lahore"}, format="json"
                    ).status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_doctor_directory_returns_only_active_doctors_and_filters(self) -> None:
        inactive_doc_user = User.objects.create_user(
            username="inactive_doc",
            email="inactive.doc@retara.local",
            password=self.password,
            full_name="Dr. Hidden Inactive",
            role_code=RoleCode.DOCTOR,
        )
        Doctor.objects.create(
            user=inactive_doc_user,
            clinic=self.clinic,
            specialty="Retina",
            city="Lahore",
            is_active=False,
        )

        second_active_user = User.objects.create_user(
            username="active_doc_2",
            email="active.doc2@retara.local",
            password=self.password,
            full_name="Dr. Hamza Noor",
            role_code=RoleCode.DOCTOR,
        )
        Doctor.objects.create(
            user=second_active_user,
            clinic=self.clinic,
            specialty="Glaucoma",
            city="Karachi",
            is_active=True,
        )

        # Unauthenticated rejected with 401.
        self.assertEqual(
            self.client.get(self.list_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        patient = User.objects.create_user(
            username="searching_patient",
            email="search.patient@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=patient)

        all_active = self.client.get(self.list_url)
        self.assertEqual(all_active.status_code, status.HTTP_200_OK)
        names = [item["full_name"] for item in all_active.json()["results"]]
        self.assertEqual(names, ["Dr. Sara Malik", "Dr. Hamza Noor"])
        self.assertNotIn("Dr. Hidden Inactive", names)
        self.assertNotIn("email", all_active.json()["results"][0])

        by_city = self.client.get(f"{self.list_url}?city=karachi")
        self.assertEqual(
            [item["full_name"] for item in by_city.json()["results"]],
            ["Dr. Hamza Noor"],
        )

        by_specialty = self.client.get(f"{self.list_url}?specialty=glaucoma")
        self.assertEqual(
            [item["full_name"] for item in by_specialty.json()["results"]],
            ["Dr. Hamza Noor"],
        )

        by_query = self.client.get(f"{self.list_url}?q=sara")
        self.assertEqual(
            [item["full_name"] for item in by_query.json()["results"]],
            ["Dr. Sara Malik"],
        )

    @override_settings(DEBUG=True)
    def test_seeded_dev_doctor_session_login_saves_and_reloads_availability_slots(
        self,
    ) -> None:
        call_command("seed_dev_users", stdout=StringIO())

        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get(reverse("auth-csrf"))
        self.assertEqual(csrf_resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf_token = client.cookies["csrftoken"].value

        login_resp = client.post(
            reverse("auth-login"),
            {"identifier": "dev_doctor", "password": "dev-only-pass-123"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        csrf_after_login = client.cookies["csrftoken"].value
        patch_resp = client.patch(
            self.me_profile_url,
            {
                "availability": [
                    {
                        "slot_start": "2026-12-21T09:00:00Z",
                        "slot_end": "2026-12-21T09:30:00Z",
                    }
                ]
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf_after_login,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(patch_resp.json()["doctor"]["availability"]), 1)

        db_slots = AvailabilitySlot.objects.filter(doctor__user__username="dev_doctor")
        self.assertEqual(db_slots.count(), 1)

        reload_resp = client.get(self.me_profile_url)
        self.assertEqual(reload_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reload_resp.json()["doctor"]["availability"]), 1)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SeedClinicsDoctorsCommandTests(APITestCase):
    @override_settings(DEBUG=True)
    def test_seed_clinics_doctors_creates_valid_relationships_and_roles(self) -> None:
        from accounts.management.commands.seed_clinics_doctors import (
            SEED_CLINICS,
            SEED_DOCTORS,
        )

        out = StringIO()
        call_command("seed_clinics_doctors", stdout=out)

        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Clinic.objects.count(), len(SEED_CLINICS))
        self.assertEqual(Doctor.objects.count(), len(SEED_DOCTORS))
        self.assertEqual(
            User.objects.filter(role__code=RoleCode.CLINIC_ADMIN).count(),
            len(SEED_CLINICS),
        )
        self.assertEqual(
            User.objects.filter(role__code=RoleCode.DOCTOR).count(),
            len(SEED_DOCTORS),
        )

        for clinic in Clinic.objects.select_related("admin_user__role").all():
            self.assertEqual(clinic.admin_user.role.code, RoleCode.CLINIC_ADMIN)
            self.assertTrue(clinic.admin_user.is_email_verified)
            self.assertTrue(clinic.admin_user.email.endswith("@retara.local"))
            self.assertFalse(clinic.admin_user.has_usable_password())
            self.assertTrue(clinic.name)
            self.assertTrue(clinic.city)

        for doctor in Doctor.objects.select_related("user__role", "clinic").all():
            self.assertEqual(doctor.user.role.code, RoleCode.DOCTOR)
            self.assertEqual(doctor.user.created_by_id, doctor.clinic.admin_user_id)
            self.assertTrue(doctor.user.is_email_verified)
            self.assertTrue(doctor.user.email.endswith("@retara.local"))
            self.assertFalse(doctor.user.has_usable_password())
            self.assertEqual(doctor.full_name, doctor.user.full_name)
            self.assertTrue(doctor.specialty)
            self.assertTrue(doctor.city)
            self.assertTrue(doctor.license_number)
            self.assertIsNotNone(doctor.consultation_fee)
            self.assertGreaterEqual(doctor.consultation_fee, Decimal("0.00"))
            self.assertIsNotNone(doctor.experience_years)

    @override_settings(DEBUG=True)
    def test_seed_clinics_doctors_diversity_active_inactive_and_pagination(self) -> None:
        call_command("seed_clinics_doctors", stdout=StringIO())

        self.assertEqual(Clinic.objects.filter(is_active=True).count(), 6)
        self.assertEqual(Clinic.objects.filter(is_active=False).count(), 1)
        self.assertEqual(Doctor.objects.filter(is_active=True).count(), 18)
        self.assertEqual(Doctor.objects.filter(is_active=False).count(), 2)

        searchable = Doctor.objects.filter(
            is_active=True,
            user__is_active=True,
            clinic__is_active=True,
        )
        self.assertEqual(searchable.count(), 16)

        cities = set(searchable.values_list("city", flat=True))
        specialties = set(searchable.values_list("specialty", flat=True))
        self.assertGreaterEqual(len(cities), 6)
        self.assertGreaterEqual(len(specialties), 8)

        patient = User.objects.create_user(
            username="disc_seed_patient",
            email="disc.seed.patient@retara.local",
            password="Str0ng-Passw0rd!",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=patient)

        list_url = reverse("doctor-list")
        page1 = self.client.get(list_url)
        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        self.assertEqual(page1.json()["count"], 16)
        self.assertEqual(len(page1.json()["results"]), 10)
        self.assertIsNotNone(page1.json()["next"])

        page2 = self.client.get(f"{list_url}?page=2")
        self.assertEqual(page2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page2.json()["results"]), 6)
        self.assertIsNone(page2.json()["next"])

        all_returned_names = {
            item["full_name"]
            for item in page1.json()["results"] + page2.json()["results"]
        }
        self.assertNotIn("Dr. Tariq Masood", all_returned_names)
        self.assertNotIn("Dr. Samina Yousuf", all_returned_names)
        self.assertNotIn("Dr. Adeel Khalid", all_returned_names)
        self.assertNotIn("Dr. Faisal Hameed", all_returned_names)

        lahore_resp = self.client.get(f"{list_url}?city=Lahore")
        self.assertEqual(lahore_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(lahore_resp.json()["count"], 4)

        glaucoma_resp = self.client.get(f"{list_url}?specialty=Glaucoma")
        self.assertEqual(glaucoma_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(glaucoma_resp.json()["count"], 3)

        name_resp = self.client.get(f"{list_url}?q=Ayesha")
        self.assertEqual(name_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["full_name"] for item in name_resp.json()["results"]],
            ["Dr. Ayesha Raza"],
        )

    @override_settings(DEBUG=True)
    def test_seed_clinics_doctors_is_idempotent(self) -> None:
        call_command("seed_clinics_doctors", stdout=StringIO())
        first_user_ids = list(User.objects.order_by("id").values_list("id", flat=True))
        first_clinic_ids = list(
            Clinic.objects.order_by("id").values_list("id", flat=True)
        )
        first_doctor_ids = list(
            Doctor.objects.order_by("id").values_list("id", flat=True)
        )

        second_out = StringIO()
        call_command("seed_clinics_doctors", stdout=second_out)
        call_command("seed_clinics_doctors", stdout=StringIO())

        self.assertEqual(
            list(User.objects.order_by("id").values_list("id", flat=True)),
            first_user_ids,
        )
        self.assertEqual(
            list(Clinic.objects.order_by("id").values_list("id", flat=True)),
            first_clinic_ids,
        )
        self.assertEqual(
            list(Doctor.objects.order_by("id").values_list("id", flat=True)),
            first_doctor_ids,
        )
        self.assertIn("clinics created=0, existing=7", second_out.getvalue())
        self.assertIn("doctors created=0, existing=20", second_out.getvalue())

    @override_settings(DEBUG=False)
    def test_seed_clinics_doctors_refuses_when_debug_false(self) -> None:
        with self.assertRaises(CommandError):
            call_command("seed_clinics_doctors")
        self.assertEqual(Clinic.objects.count(), 0)
        self.assertEqual(Doctor.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_seed_clinics_doctors_preserves_unrelated_and_existing_records(self) -> None:
        call_command("seed_dev_users", stdout=StringIO())
        dev_clinic = Clinic.objects.get(admin_user__username="dev_clinic")
        dev_doctor = Doctor.objects.get(user__username="dev_doctor")

        call_command("seed_clinics_doctors", stdout=StringIO())

        self.assertEqual(Clinic.objects.count(), 8)
        self.assertEqual(Doctor.objects.count(), 21)
        # Modify a seeded clinic and verify repeated execution does not overwrite it.
        seeded_clinic = Clinic.objects.get(
            admin_user__username="seed_clinic_lahore_vision"
        )
        seeded_clinic.description = "Custom local test description"
        seeded_clinic.save(update_fields=["description"])

        inactive_clinic_doctor = Doctor.objects.select_related("clinic", "user").get(
            user__username="seed_doc_faisal_hameed_closed_clinic"
        )
        self.assertTrue(inactive_clinic_doctor.is_active)
        self.assertTrue(inactive_clinic_doctor.user.is_active)
        self.assertFalse(inactive_clinic_doctor.clinic.is_active)

        call_command("seed_clinics_doctors", stdout=StringIO())

        dev_clinic.refresh_from_db()
        dev_doctor.refresh_from_db()
        seeded_clinic.refresh_from_db()
        self.assertEqual(dev_clinic.name, "Retara Dev Eye Clinic")
        self.assertEqual(dev_doctor.full_name, "Dr. Dev Doctor")
        self.assertEqual(seeded_clinic.description, "Custom local test description")
        self.assertEqual(Clinic.objects.count(), 8)
        self.assertEqual(Doctor.objects.count(), 21)


class DoctorClinicSearchApiTests(APITestCase):
    def setUp(self) -> None:
        self.password = "Str0ng-Passw0rd!"
        self.doctor_list_url = reverse("doctor-list")
        self.clinic_list_url = reverse("clinic-list")

        self.patient = User.objects.create_user(
            username="s120_patient",
            email="s120.patient@retara.local",
            password=self.password,
            full_name="Patient Tester",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )

        # Active clinic 1: Lahore, two matching Retina/Glaucoma doctors + inactive ones
        self.clinic_lahore_admin = User.objects.create_user(
            username="s120_cadmin_lahore",
            email="cadmin.lahore@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic_lahore = Clinic.objects.create(
            admin_user=self.clinic_lahore_admin,
            name="Lahore Vision Care Center",
            city="Lahore",
            address="42-B Jail Road, Lahore",
            phone="+92-42-5551001",
            contact_email="info@lahorevision.retara.local",
            description="Retina and glaucoma care in Lahore.",
            is_active=True,
        )

        # Active clinic 2: Karachi, two active doctors with "Retina" in specialty
        self.clinic_karachi_admin = User.objects.create_user(
            username="s120_cadmin_karachi",
            email="cadmin.karachi@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic_karachi = Clinic.objects.create(
            admin_user=self.clinic_karachi_admin,
            name="Clifton Eye & Retina Clinic",
            city="Karachi",
            address="Suite 14, Clifton, Karachi",
            phone="+92-21-5551002",
            contact_email="info@cliftoneye.retara.local",
            description="Retinal diagnostics in Karachi.",
            is_active=True,
        )

        # Active clinic 3: Islamabad, only an inactive doctor with Neuro-Ophthalmology
        self.clinic_isb_admin = User.objects.create_user(
            username="s120_cadmin_isb",
            email="cadmin.isb@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic_isb = Clinic.objects.create(
            admin_user=self.clinic_isb_admin,
            name="Islamabad Sight Clinic",
            city="Islamabad",
            address="F-8 Markaz, Islamabad",
            phone="+92-51-5551003",
            contact_email="info@isbsight.retara.local",
            description="Eye care in Islamabad.",
            is_active=True,
        )

        # Inactive clinic (is_active=False)
        self.clinic_inactive_admin = User.objects.create_user(
            username="s120_cadmin_inactive",
            email="cadmin.inactive@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic_inactive = Clinic.objects.create(
            admin_user=self.clinic_inactive_admin,
            name="Closed Legacy Eye Clinic",
            city="Lahore",
            address="Gulberg, Lahore",
            phone="+92-42-5551999",
            contact_email="closed@legacy.retara.local",
            is_active=False,
        )

        # Active clinic whose admin_user is deactivated (is_active=False)
        self.clinic_disabled_admin = User.objects.create_user(
            username="s120_cadmin_disabled",
            email="cadmin.disabled@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_active=False,
            is_email_verified=True,
        )
        self.clinic_disabled_owner = Clinic.objects.create(
            admin_user=self.clinic_disabled_admin,
            name="Suspended Admin Eye Clinic",
            city="Multan",
            address="Abdali Road, Multan",
            is_active=True,
        )

        # Active doctors
        self.doc_ayesha = self._create_doctor(
            username="s120_doc_ayesha",
            full_name="Dr. Ayesha Raza",
            clinic=self.clinic_lahore,
            specialty="Vitreoretinal Surgery",
            city="Lahore",
            fee=Decimal("3000.00"),
            experience_years=12,
        )
        self.doc_bilal = self._create_doctor(
            username="s120_doc_bilal",
            full_name="Dr. Bilal Siddiqui",
            clinic=self.clinic_lahore,
            specialty="Glaucoma",
            city="Lahore",
            fee=Decimal("2500.00"),
            experience_years=9,
        )
        self.doc_hina = self._create_doctor(
            username="s120_doc_hina",
            full_name="Dr. Hina Qureshi",
            clinic=self.clinic_karachi,
            specialty="Medical Retina",
            city="Karachi",
            fee=Decimal("3200.00"),
            experience_years=10,
        )
        self.doc_salman = self._create_doctor(
            username="s120_doc_salman",
            full_name="Dr. Salman Akhtar",
            clinic=self.clinic_karachi,
            specialty="Vitreoretinal Surgery",
            city="Karachi",
            fee=Decimal("3500.00"),
            experience_years=14,
        )

        # Excluded doctors covering every inactive rule
        self.doc_inactive_profile = self._create_doctor(
            username="s120_doc_inactive_prof",
            full_name="Dr. Hidden Profile",
            clinic=self.clinic_isb,
            specialty="Neuro-Ophthalmology",
            city="Islamabad",
            is_active=False,
            user_is_active=True,
        )
        self.doc_inactive_user = self._create_doctor(
            username="s120_doc_inactive_user",
            full_name="Dr. Disabled Account",
            clinic=self.clinic_isb,
            specialty="Cornea & External Disease",
            city="Islamabad",
            is_active=True,
            user_is_active=False,
        )
        self.doc_closed_clinic = self._create_doctor(
            username="s120_doc_closed_clinic",
            full_name="Dr. Closed Clinic",
            clinic=self.clinic_inactive,
            specialty="Cataract & Refractive Surgery",
            city="Lahore",
            is_active=True,
            user_is_active=True,
        )
        self.doc_disabled_clinic_admin = self._create_doctor(
            username="s120_doc_disabled_cadmin",
            full_name="Dr. Disabled Clinic Admin",
            clinic=self.clinic_disabled_owner,
            specialty="General Ophthalmology",
            city="Multan",
            is_active=True,
            user_is_active=True,
        )

    def _create_doctor(
        self,
        *,
        username: str,
        full_name: str,
        clinic: Clinic,
        specialty: str,
        city: str,
        fee: Decimal = Decimal("2000.00"),
        experience_years: int = 5,
        is_active: bool = True,
        user_is_active: bool = True,
    ) -> Doctor:
        user = User.objects.create_user(
            username=username,
            email=f"{username}@retara.local",
            password=self.password,
            full_name=full_name,
            role_code=RoleCode.DOCTOR,
            created_by=clinic.admin_user,
            is_active=user_is_active,
            is_email_verified=True,
        )
        return Doctor.objects.create(
            user=user,
            clinic=clinic,
            full_name=full_name,
            specialty=specialty,
            city=city,
            consultation_fee=fee,
            license_number=f"PMDC-{username}",
            experience_years=experience_years,
            bio=f"Bio for {full_name}",
            is_active=is_active,
        )

    def test_authentication_and_role_permissions(self) -> None:
        self.assertEqual(
            self.client.get(self.doctor_list_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(self.clinic_list_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.patient)
        self.assertEqual(
            self.client.get(self.doctor_list_url).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.clinic_list_url).status_code,
            status.HTTP_200_OK,
        )

        other_role_user = User.objects.create_user(
            username="s120_pharmacy_viewer",
            email="s120.pharmacy@retara.local",
            password=self.password,
            role_code=RoleCode.PHARMACY_USER,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=other_role_user)
        self.assertEqual(
            self.client.get(self.doctor_list_url).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.clinic_list_url).status_code,
            status.HTTP_200_OK,
        )

    def test_doctor_search_filters_active_only_and_public_fields(self) -> None:
        self.client.force_authenticate(user=self.patient)

        with self.assertNumQueries(3):
            all_resp = self.client.get(self.doctor_list_url)
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        payload = all_resp.json()
        self.assertEqual(payload["count"], 4)
        self.assertEqual(
            [item["id"] for item in payload["results"]],
            [
                self.doc_ayesha.id,
                self.doc_bilal.id,
                self.doc_hina.id,
                self.doc_salman.id,
            ],
        )

        returned_names = {item["full_name"] for item in payload["results"]}
        self.assertNotIn("Dr. Hidden Profile", returned_names)
        self.assertNotIn("Dr. Disabled Account", returned_names)
        self.assertNotIn("Dr. Closed Clinic", returned_names)
        self.assertNotIn("Dr. Disabled Clinic Admin", returned_names)

        # Public field validation: no private/internal attributes exposed
        sample = payload["results"][0]
        self.assertEqual(
            set(sample.keys()),
            {
                "id",
                "full_name",
                "clinic_id",
                "clinic_name",
                "specialty",
                "city",
                "consultation_fee",
                "fee",
                "experience_years",
                "bio",
                "availability",
                "is_active",
            },
        )
        for forbidden_key in (
            "email",
            "username",
            "password",
            "user_id",
            "license_number",
            "failed_login_attempts",
            "locked_until",
        ):
            self.assertNotIn(forbidden_key, sample)

        # Name search via ?name= and ?q= (case-insensitive partial)
        by_name = self.client.get(f"{self.doctor_list_url}?name=aYeShA")
        self.assertEqual(by_name.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["full_name"] for item in by_name.json()["results"]],
            ["Dr. Ayesha Raza"],
        )

        by_q_clinic = self.client.get(f"{self.doctor_list_url}?q=clifton")
        self.assertEqual(
            [item["full_name"] for item in by_q_clinic.json()["results"]],
            ["Dr. Hina Qureshi", "Dr. Salman Akhtar"],
        )

        # City + specialty + name combined filters
        combined = self.client.get(
            f"{self.doctor_list_url}?city=kArA&specialty=rEtInA&name=salman"
        )
        self.assertEqual(combined.status_code, status.HTTP_200_OK)
        self.assertEqual(combined.json()["count"], 1)
        self.assertEqual(
            combined.json()["results"][0]["full_name"],
            "Dr. Salman Akhtar",
        )

        # Empty results
        empty = self.client.get(f"{self.doctor_list_url}?city=Quetta")
        self.assertEqual(empty.status_code, status.HTTP_200_OK)
        self.assertEqual(
            empty.json(),
            {"count": 0, "next": None, "previous": None, "results": []},
        )

    def test_clinic_search_filters_active_only_deduplication_and_public_fields(self) -> None:
        self.client.force_authenticate(user=self.patient)

        with self.assertNumQueries(3):
            all_resp = self.client.get(self.clinic_list_url)
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        payload = all_resp.json()
        self.assertEqual(payload["count"], 3)
        self.assertEqual(
            [item["id"] for item in payload["results"]],
            [
                self.clinic_lahore.id,
                self.clinic_karachi.id,
                self.clinic_isb.id,
            ],
        )

        returned_names = {item["name"] for item in payload["results"]}
        self.assertNotIn("Closed Legacy Eye Clinic", returned_names)
        self.assertNotIn("Suspended Admin Eye Clinic", returned_names)

        # Public field validation
        lahore_item = payload["results"][0]
        self.assertEqual(
            set(lahore_item.keys()),
            {
                "id",
                "name",
                "city",
                "address",
                "phone",
                "contact_email",
                "description",
                "specialties",
                "doctor_count",
                "is_active",
            },
        )
        self.assertEqual(
            lahore_item["specialties"],
            ["Glaucoma", "Vitreoretinal Surgery"],
        )
        self.assertEqual(lahore_item["doctor_count"], 2)
        for forbidden_key in (
            "admin_user",
            "admin_user_id",
            "password",
            "username",
            "profile_completed_at",
            "created_at",
            "updated_at",
        ):
            self.assertNotIn(forbidden_key, lahore_item)

        # Clinic name search (case-insensitive partial)
        by_name = self.client.get(f"{self.clinic_list_url}?name=vIsIoN")
        self.assertEqual(
            [item["name"] for item in by_name.json()["results"]],
            ["Lahore Vision Care Center"],
        )

        # Clinic city filter
        by_city = self.client.get(f"{self.clinic_list_url}?city=kArAcHi")
        self.assertEqual(
            [item["name"] for item in by_city.json()["results"]],
            ["Clifton Eye & Retina Clinic"],
        )

        # Specialty filter: Karachi has TWO active doctors matching "retina" -> must return clinic once
        by_specialty_retina = self.client.get(f"{self.clinic_list_url}?specialty=rEtInA")
        self.assertEqual(by_specialty_retina.status_code, status.HTTP_200_OK)
        self.assertEqual(by_specialty_retina.json()["count"], 2)
        self.assertEqual(
            [item["name"] for item in by_specialty_retina.json()["results"]],
            ["Lahore Vision Care Center", "Clifton Eye & Retina Clinic"],
        )

        # Combined filters (city + specialty + name)
        combined = self.client.get(
            f"{self.clinic_list_url}?name=clifton&city=karachi&specialty=retina"
        )
        self.assertEqual(combined.json()["count"], 1)
        self.assertEqual(
            combined.json()["results"][0]["name"],
            "Clifton Eye & Retina Clinic",
        )

        # Inactive doctors must NOT qualify a clinic under specialty or q search
        inactive_prof_specialty = self.client.get(
            f"{self.clinic_list_url}?specialty=Neuro-Ophthalmology"
        )
        self.assertEqual(inactive_prof_specialty.json()["count"], 0)
        self.assertEqual(inactive_prof_specialty.json()["results"], [])

        inactive_user_specialty = self.client.get(
            f"{self.clinic_list_url}?specialty=Cornea"
        )
        self.assertEqual(inactive_user_specialty.json()["count"], 0)

        # Islamabad clinic only has inactive doctors, so doctor_count=0 and specialties=[]
        isb_item = payload["results"][2]
        self.assertEqual(isb_item["name"], "Islamabad Sight Clinic")
        self.assertEqual(isb_item["specialties"], [])
        self.assertEqual(isb_item["doctor_count"], 0)

        # Generic q matches clinic name, city, address, or active doctor specialty
        by_q_specialty = self.client.get(f"{self.clinic_list_url}?q=glaucoma")
        self.assertEqual(
            [item["name"] for item in by_q_specialty.json()["results"]],
            ["Lahore Vision Care Center"],
        )
        by_q_inactive_specialty = self.client.get(f"{self.clinic_list_url}?q=Neuro")
        self.assertEqual(by_q_inactive_specialty.json()["count"], 0)

    def test_pagination_stable_ordering_and_invalid_pages_for_doctors_and_clinics(self) -> None:
        # Add 11 more active clinics and 11 more active doctors -> 14 active clinics, 15 active doctors
        for idx in range(1, 12):
            admin = User.objects.create_user(
                username=f"s120_extra_cadmin_{idx}",
                email=f"extra.cadmin.{idx}@retara.local",
                password=self.password,
                role_code=RoleCode.CLINIC_ADMIN,
                is_email_verified=True,
            )
            clinic = Clinic.objects.create(
                admin_user=admin,
                name=f"Extra Eye Clinic {idx:02d}",
                city="Rawalpindi",
                address=f"Street {idx}, Rawalpindi",
                is_active=True,
            )
            self._create_doctor(
                username=f"s120_extra_doc_{idx}",
                full_name=f"Dr. Extra {idx:02d}",
                clinic=clinic,
                specialty="General Ophthalmology",
                city="Rawalpindi",
            )

        self.client.force_authenticate(user=self.patient)

        for url, expected_total, expected_page2_count in (
            (self.doctor_list_url, 15, 5),
            (self.clinic_list_url, 14, 4),
        ):
            with self.subTest(url=url):
                p1 = self.client.get(url)
                self.assertEqual(p1.status_code, status.HTTP_200_OK)
                p1_json = p1.json()
                self.assertEqual(p1_json["count"], expected_total)
                self.assertIsNotNone(p1_json["next"])
                self.assertIsNone(p1_json["previous"])
                self.assertEqual(len(p1_json["results"]), 10)

                p2 = self.client.get(f"{url}?page=2")
                self.assertEqual(p2.status_code, status.HTTP_200_OK)
                p2_json = p2.json()
                self.assertEqual(p2_json["count"], expected_total)
                self.assertIsNone(p2_json["next"])
                self.assertIsNotNone(p2_json["previous"])
                self.assertEqual(len(p2_json["results"]), expected_page2_count)

                p1_ids = [item["id"] for item in p1_json["results"]]
                p2_ids = [item["id"] for item in p2_json["results"]]
                self.assertEqual(p1_ids, sorted(p1_ids))
                self.assertEqual(p2_ids, sorted(p2_ids))
                self.assertTrue(set(p1_ids).isdisjoint(set(p2_ids)))
                self.assertLess(max(p1_ids), min(p2_ids))

                # Stable ordering across repeated requests
                p1_repeat = self.client.get(f"{url}?page=1").json()
                self.assertEqual(
                    [item["id"] for item in p1_repeat["results"]],
                    p1_ids,
                )

                # Invalid page parameters
                for invalid_page in ("0", "-1", "abc", "99"):
                    invalid_resp = self.client.get(f"{url}?page={invalid_page}")
                    self.assertEqual(invalid_resp.status_code, status.HTTP_404_NOT_FOUND)
