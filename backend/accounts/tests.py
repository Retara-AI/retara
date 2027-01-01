import threading
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.apps import apps
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, connections, transaction
from django.db.models import ProtectedError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase

from .models import (
    ANALYSIS_CONSENT_VERSION,
    EMAIL_VERIFICATION_TOKEN_TTL,
    PASSWORD_RESET_TOKEN_TTL,
    SEEDED_ROLES,
    AuditLog,
    AvailabilitySlot,
    Clinic,
    ConsentRecord,
    Doctor,
    EmailToken,
    ImageAnalysisConsent,
    Pharmacy,
    Role,
    RoleCode,
    ScreeningUpload,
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

        clinic = Clinic.objects.create(
            admin_user=self.clinic_admin, name="Valid Clinic"
        )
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
        self.assertEqual(
            User.objects.filter(email__iexact="new.patient@retara.local").count(), 1
        )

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

        EmailToken.objects.filter(purpose=EmailToken.Purpose.PASSWORD_RESET).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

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
        confirm = self._confirm(client, csrf, reset_token, self.new_password)
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

        login = client.post(
            reverse("auth-login"),
            {"identifier": self.user.username, "password": self.new_password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)

    def test_case_insensitive_email_matching_and_1h_expiry(self) -> None:
        client, csrf = self._client()
        before = timezone.now()
        resp = self._request_reset(client, csrf, "  RESET.Patient@Retara.LOCAL  ")
        after = timezone.now()

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("1 hour", resp.json()["message"])
        self.assertEqual(PASSWORD_RESET_TOKEN_TTL, timedelta(hours=1))
        self.assertEqual(EMAIL_VERIFICATION_TOKEN_TTL, timedelta(hours=24))

        reset_token_obj = EmailToken.objects.get(
            user=self.user,
            purpose=EmailToken.Purpose.PASSWORD_RESET,
        )
        self.assertGreaterEqual(
            reset_token_obj.expires_at,
            before + timedelta(hours=1) - timedelta(seconds=2),
        )
        self.assertLessEqual(
            reset_token_obj.expires_at,
            after + timedelta(hours=1) + timedelta(seconds=2),
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn("1 hour", mail.outbox[0].body)
        self.assertIn("/reset-password?token=", mail.outbox[0].body)

        # Registration email verification expiry must remain 24 hours.
        mail.outbox.clear()
        reg_before = timezone.now()
        reg_resp = client.post(
            reverse("auth-register"),
            {
                "full_name": "Verify Patient",
                "email": "verify.ttl@retara.local",
                "password": self.new_password,
                "terms_accepted": True,
                "privacy_accepted": True,
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        reg_after = timezone.now()
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        verify_token = EmailToken.objects.get(
            user__email="verify.ttl@retara.local",
            purpose=EmailToken.Purpose.VERIFY,
        )
        self.assertGreaterEqual(
            verify_token.expires_at,
            reg_before + timedelta(hours=24) - timedelta(seconds=2),
        )
        self.assertLessEqual(
            verify_token.expires_at,
            reg_after + timedelta(hours=24) + timedelta(seconds=2),
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("24 hours", mail.outbox[0].body)

    def test_only_the_newest_link_exists_in_db(self) -> None:
        client, csrf = self._client()
        self._request_reset(client, csrf, self.user.email)
        first = self._emailed_token()

        mail.outbox.clear()
        self._request_reset(client, csrf, self.user.email)
        second = self._emailed_token()

        unused = EmailToken.objects.filter(
            user=self.user,
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            used_at__isnull=True,
        )
        self.assertEqual(unused.count(), 1)
        self.assertEqual(unused.first().token, second)
        self.assertNotEqual(first, second)

    def test_email_verification_token_cannot_reset_password(self) -> None:
        verify_token = EmailToken.issue(
            self.user,
            purpose=EmailToken.Purpose.VERIFY,
            ttl=EMAIL_VERIFICATION_TOKEN_TTL,
        )
        client, csrf = self._client()
        resp = self._confirm(client, csrf, verify_token.token, self.new_password)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "invalid_token")

        verify_token.refresh_from_db()
        self.assertIsNone(verify_token.used_at)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old_password))

    def test_reset_clears_must_change_password_for_forced_change_roles(self) -> None:
        role_workspaces = (
            (RoleCode.CLINIC_ADMIN, "clinic-admin"),
            (RoleCode.DOCTOR, "doctor"),
            (RoleCode.PHARMACY_USER, "pharmacy"),
        )
        for role_code, slug in role_workspaces:
            with self.subTest(role=role_code):
                mail.outbox.clear()
                cache.clear()
                account = User.objects.create_user(
                    username=f"reset_fc_{role_code}",
                    email=f"reset.fc.{role_code}@retara.local",
                    password=self.old_password,
                    role_code=role_code,
                    is_email_verified=True,
                    must_change_password=True,
                )
                self.assertTrue(account.requires_password_change)

                client, csrf = self._client()
                # Confirm initial forced password-change gate remains active before reset.
                temp_login = client.post(
                    reverse("auth-login"),
                    {"identifier": account.username, "password": self.old_password},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                self.assertEqual(temp_login.status_code, status.HTTP_200_OK)
                self.assertTrue(temp_login.json()["user"]["must_change_password"])
                gated = client.get(reverse(f"workspace-{slug}"))
                self.assertEqual(gated.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(gated.json()["code"], "password_change_required")

                csrf = client.cookies["csrftoken"].value
                client.post(reverse("auth-logout"), HTTP_X_CSRFTOKEN=csrf)
                csrf = client.cookies["csrftoken"].value

                # Perform email-link password reset.
                req = self._request_reset(client, csrf, account.email)
                self.assertEqual(req.status_code, status.HTTP_200_OK)
                token = self._emailed_token()

                confirm = self._confirm(client, csrf, token, self.new_password)
                self.assertEqual(confirm.status_code, status.HTTP_200_OK)
                self.assertEqual(confirm.json()["code"], "password_reset")

                account.refresh_from_db()
                self.assertFalse(account.must_change_password)
                self.assertFalse(account.requires_password_change)
                self.assertTrue(account.check_password(self.new_password))
                self.assertFalse(account.check_password(self.old_password))

                # Old password fails; new password signs in without forced redirect.
                old_login = client.post(
                    reverse("auth-login"),
                    {"identifier": account.username, "password": self.old_password},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                self.assertEqual(old_login.status_code, status.HTTP_401_UNAUTHORIZED)

                new_login = client.post(
                    reverse("auth-login"),
                    {"identifier": account.username, "password": self.new_password},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                self.assertEqual(new_login.status_code, status.HTTP_200_OK)
                self.assertFalse(new_login.json()["user"]["must_change_password"])
                self.assertEqual(
                    client.get(reverse(f"workspace-{slug}")).status_code,
                    status.HTTP_200_OK,
                )

    def test_failed_reset_preserves_password_lockout_and_must_change_flag(self) -> None:
        locked_until = timezone.now() + timedelta(minutes=10)
        pending_doc = User.objects.create_user(
            username="reset_fail_doc",
            email="reset.fail.doc@retara.local",
            password=self.old_password,
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
            must_change_password=True,
            failed_login_attempts=4,
            locked_until=locked_until,
        )
        verify_token = EmailToken.issue(
            pending_doc,
            purpose=EmailToken.Purpose.VERIFY,
            ttl=EMAIL_VERIFICATION_TOKEN_TTL,
        )
        expired_token = EmailToken.objects.create(
            user=pending_doc,
            token="expired-reset-token-for-flag-test",
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        used_token = EmailToken.objects.create(
            user=pending_doc,
            token="used-reset-token-for-flag-test",
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            expires_at=timezone.now() + timedelta(hours=1),
            used_at=timezone.now() - timedelta(minutes=5),
        )
        valid_token = EmailToken.issue(
            pending_doc,
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            ttl=PASSWORD_RESET_TOKEN_TTL,
        )

        client, csrf = self._client()
        cases = (
            ("invalid_token", "nonexistent-token", self.new_password),
            ("verify_token", verify_token.token, self.new_password),
            ("expired_token", expired_token.token, self.new_password),
            ("used_token", used_token.token, self.new_password),
            ("weak_password", valid_token.token, "short1!"),
            (
                "too_short_policy",
                valid_token.token,
                "A1!" + "x" * (settings.PASSWORD_MIN_LENGTH - 4),
            ),
        )
        for label, tok, pw in cases:
            with self.subTest(case=label):
                cache.clear()
                resp = self._confirm(client, csrf, tok, pw)
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                pending_doc.refresh_from_db()
                self.assertTrue(pending_doc.must_change_password)
                self.assertTrue(pending_doc.check_password(self.old_password))
                self.assertEqual(pending_doc.failed_login_attempts, 4)
                self.assertIsNotNone(pending_doc.locked_until)

        valid_token.refresh_from_db()
        self.assertIsNone(valid_token.used_at)

    def test_reset_succeeds_for_all_five_roles_without_changing_role_or_status(
        self,
    ) -> None:
        all_roles = (
            (RoleCode.SUPER_ADMIN, True, True),
            (RoleCode.CLINIC_ADMIN, True, True),
            (RoleCode.DOCTOR, True, True),
            (RoleCode.PHARMACY_USER, True, True),
            (RoleCode.PATIENT, False, True),
        )
        for role_code, verified, active in all_roles:
            with self.subTest(role=role_code):
                mail.outbox.clear()
                cache.clear()
                account = User.objects.create_user(
                    username=f"reset_all_{role_code}",
                    email=f"reset.all.{role_code}@retara.local",
                    password=self.old_password,
                    role_code=role_code,
                    is_email_verified=verified,
                    is_active=active,
                    must_change_password=False,
                )
                client, csrf = self._client()
                self.assertEqual(
                    self._request_reset(client, csrf, account.email).status_code,
                    status.HTTP_200_OK,
                )
                token = self._emailed_token()
                confirm = self._confirm(client, csrf, token, self.new_password)
                self.assertEqual(confirm.status_code, status.HTTP_200_OK)

                account.refresh_from_db()
                self.assertEqual(account.role.code, role_code)
                self.assertEqual(account.is_email_verified, verified)
                self.assertEqual(account.is_active, active)
                self.assertFalse(account.must_change_password)
                self.assertTrue(account.check_password(self.new_password))

                if verified:
                    login = client.post(
                        reverse("auth-login"),
                        {"identifier": account.username, "password": self.new_password},
                        format="json",
                        HTTP_X_CSRFTOKEN=csrf,
                    )
                    self.assertEqual(login.status_code, status.HTTP_200_OK)
                    self.assertFalse(login.json()["user"]["must_change_password"])

    def test_csrf_enforced_on_password_reset_endpoints(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        req_resp = client.post(
            self.request_url,
            {"email": self.user.email},
            format="json",
        )
        self.assertEqual(req_resp.status_code, status.HTTP_403_FORBIDDEN)

        confirm_resp = client.post(
            self.confirm_url,
            {"token": "some-token", "password": self.new_password},
            format="json",
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_password_reset_throttle_returns_429(self) -> None:
        client, csrf = self._client()
        throttled = None
        for _ in range(6):
            resp = self._request_reset(client, csrf, "unknown@retara.local")
            if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                throttled = resp
                break

        self.assertIsNotNone(throttled)
        assert throttled is not None
        self.assertEqual(throttled.json()["code"], "too_many_requests")

        # Confirm endpoint shares the same throttle scope.
        cache.clear()
        confirm_throttled = None
        for _ in range(6):
            resp = self._confirm(client, csrf, "invalid-token", self.new_password)
            if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                confirm_throttled = resp
                break

        self.assertIsNotNone(confirm_throttled)
        assert confirm_throttled is not None
        self.assertEqual(confirm_throttled.json()["code"], "too_many_requests")

    def test_confirm_rejects_missing_token_and_missing_password(self) -> None:
        client, csrf = self._client()

        missing_token = client.post(
            self.confirm_url,
            {"password": self.new_password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(missing_token.status_code, status.HTTP_400_BAD_REQUEST)
        missing_token_body = missing_token.json()
        self.assertEqual(missing_token_body["code"], "validation_error")
        self.assertIn("token", missing_token_body["fields"])

        self._request_reset(client, csrf, self.user.email)
        token = self._emailed_token()
        missing_password = client.post(
            self.confirm_url,
            {"token": token},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(missing_password.status_code, status.HTTP_400_BAD_REQUEST)
        missing_password_body = missing_password.json()
        self.assertEqual(missing_password_body["code"], "validation_error")
        self.assertIn("password", missing_password_body["fields"])

        # Invalid payloads must not consume the token; a valid confirm still succeeds.
        confirm = self._confirm(client, csrf, token, self.new_password)
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)

    def test_password_reset_invalidates_existing_sessions(self) -> None:
        logged_in_client, logged_in_csrf = self._client()
        login = logged_in_client.post(
            reverse("auth-login"),
            {"identifier": self.user.username, "password": self.old_password},
            format="json",
            HTTP_X_CSRFTOKEN=logged_in_csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(
            logged_in_client.get(reverse("auth-me")).status_code,
            status.HTTP_200_OK,
        )

        reset_client, reset_csrf = self._client()
        self._request_reset(reset_client, reset_csrf, self.user.email)
        token = self._emailed_token()
        confirm = self._confirm(reset_client, reset_csrf, token, self.new_password)
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)

        # Password change invalidates existing Django session auth hashes.
        me_after_reset = logged_in_client.get(reverse("auth-me"))
        self.assertEqual(me_after_reset.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(me_after_reset.json()["code"], "not_authenticated")

        old_login_client, old_login_csrf = self._client()
        old_login = old_login_client.post(
            reverse("auth-login"),
            {"identifier": self.user.username, "password": self.old_password},
            format="json",
            HTTP_X_CSRFTOKEN=old_login_csrf,
        )
        self.assertEqual(old_login.status_code, status.HTTP_401_UNAUTHORIZED)

        new_login_client, new_login_csrf = self._client()
        new_login = new_login_client.post(
            reverse("auth-login"),
            {"identifier": self.user.username, "password": self.new_password},
            format="json",
            HTTP_X_CSRFTOKEN=new_login_csrf,
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetConcurrencyTests(APITransactionTestCase):
    """PostgreSQL concurrency tests using real transactions and row locks."""

    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        for code, name in SEEDED_ROLES:
            Role.objects.get_or_create(code=code, defaults={"name": name})
        self.old_password = "Old-Passw0rd!123"
        self.user = User.objects.create_user(
            username="concurrent_doc",
            email="concurrent.doc@retara.local",
            password=self.old_password,
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
            must_change_password=True,
            failed_login_attempts=5,
            locked_until=timezone.now() + timedelta(minutes=10),
        )
        self.request_url = reverse("auth-password-reset")
        self.confirm_url = reverse("auth-password-reset-confirm")

    def _new_csrf_client(self) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        resp = client.get(reverse("auth-csrf"))
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        return client, client.cookies["csrftoken"].value

    def test_concurrent_confirm_allows_only_one_success(self) -> None:
        token = EmailToken.issue(
            self.user,
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            ttl=PASSWORD_RESET_TOKEN_TTL,
        )
        passwords = ("Winner-One!2026", "Winner-Two!2026")
        barrier = threading.Barrier(2)
        results: list[tuple[str, int, str]] = []
        errors: list[Exception] = []

        def worker(candidate_password: str) -> None:
            try:
                client, csrf = self._new_csrf_client()
                barrier.wait(timeout=10)
                resp = client.post(
                    self.confirm_url,
                    {"token": token.token, "password": candidate_password},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                results.append(
                    (candidate_password, resp.status_code, resp.json().get("code", ""))
                )
            except Exception as exc:  # pragma: no cover - surfaced by assertEqual
                errors.append(exc)
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=worker, args=(pw,)) for pw in passwords
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
            self.assertFalse(thread.is_alive(), "Concurrent confirm thread timed out.")

        self.assertEqual(errors, [])
        self.assertEqual(len(results), 2)

        successes = [item for item in results if item[1] == status.HTTP_200_OK]
        failures = [item for item in results if item[1] == status.HTTP_400_BAD_REQUEST]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(failures), 1)
        self.assertEqual(successes[0][2], "password_reset")
        self.assertEqual(failures[0][2], "token_used")

        winning_password = successes[0][0]
        losing_password = failures[0][0]

        self.user.refresh_from_db()
        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)
        self.assertTrue(self.user.check_password(winning_password))
        self.assertFalse(self.user.check_password(losing_password))
        self.assertFalse(self.user.check_password(self.old_password))
        self.assertFalse(self.user.must_change_password)
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

    def test_concurrent_reset_requests_leave_only_newest_usable_token(self) -> None:
        barrier = threading.Barrier(2)
        statuses: list[int] = []
        errors: list[Exception] = []

        def worker() -> None:
            try:
                client, csrf = self._new_csrf_client()
                barrier.wait(timeout=10)
                resp = client.post(
                    self.request_url,
                    {"email": self.user.email},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                statuses.append(resp.status_code)
            except Exception as exc:  # pragma: no cover - surfaced by assertEqual
                errors.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
            self.assertFalse(thread.is_alive(), "Concurrent request thread timed out.")

        self.assertEqual(errors, [])
        self.assertEqual(statuses, [status.HTTP_200_OK, status.HTTP_200_OK])

        unused_tokens = list(
            EmailToken.objects.filter(
                user=self.user,
                purpose=EmailToken.Purpose.PASSWORD_RESET,
                used_at__isnull=True,
            )
        )
        self.assertEqual(len(unused_tokens), 1)
        surviving_token = unused_tokens[0].token

        emailed_tokens = [
            message.body.split("token=", 1)[1].split("\n", 1)[0].strip()
            for message in mail.outbox
        ]
        self.assertEqual(len(emailed_tokens), 2)
        self.assertIn(surviving_token, emailed_tokens)

        superseded_tokens = [t for t in emailed_tokens if t != surviving_token]
        self.assertEqual(len(superseded_tokens), 1)

        client, csrf = self._new_csrf_client()
        stale = client.post(
            self.confirm_url,
            {"token": superseded_tokens[0], "password": "New-Passw0rd!789"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(stale.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(stale.json()["code"], "invalid_token")

        fresh = client.post(
            self.confirm_url,
            {"token": surviving_token, "password": "New-Passw0rd!789"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(fresh.status_code, status.HTTP_200_OK)
        self.assertEqual(fresh.json()["code"], "password_reset")

    def test_concurrent_request_and_confirm_do_not_deadlock(self) -> None:
        initial_token = EmailToken.issue(
            self.user,
            purpose=EmailToken.Purpose.PASSWORD_RESET,
            ttl=PASSWORD_RESET_TOKEN_TTL,
        )
        barrier = threading.Barrier(2)
        outcomes: dict[str, tuple[int, str]] = {}
        errors: list[Exception] = []

        def requester() -> None:
            try:
                client, csrf = self._new_csrf_client()
                barrier.wait(timeout=10)
                resp = client.post(
                    self.request_url,
                    {"email": self.user.email},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                outcomes["request"] = (resp.status_code, resp.json().get("code", ""))
            except Exception as exc:  # pragma: no cover
                errors.append(exc)
            finally:
                connections.close_all()

        def confirmer() -> None:
            try:
                client, csrf = self._new_csrf_client()
                barrier.wait(timeout=10)
                resp = client.post(
                    self.confirm_url,
                    {"token": initial_token.token, "password": "Race-Passw0rd!2026"},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf,
                )
                outcomes["confirm"] = (resp.status_code, resp.json().get("code", ""))
            except Exception as exc:  # pragma: no cover
                errors.append(exc)
            finally:
                connections.close_all()

        t_req = threading.Thread(target=requester)
        t_conf = threading.Thread(target=confirmer)
        t_req.start()
        t_conf.start()
        t_req.join(timeout=15)
        t_conf.join(timeout=15)
        self.assertFalse(t_req.is_alive())
        self.assertFalse(t_conf.is_alive())

        self.assertEqual(errors, [])
        self.assertEqual(outcomes["request"], (status.HTTP_200_OK, "reset_requested"))
        self.assertIn(
            outcomes["confirm"],
            (
                (status.HTTP_200_OK, "password_reset"),
                (status.HTTP_400_BAD_REQUEST, "invalid_token"),
            ),
        )
        # Either way, at most one unused reset token remains (the newly requested one).
        self.assertEqual(
            EmailToken.objects.filter(
                user=self.user,
                purpose=EmailToken.Purpose.PASSWORD_RESET,
                used_at__isnull=True,
            ).count(),
            1,
        )


class SeedDevUsersCommandTests(APITestCase):
    @override_settings(DEBUG=True)
    def test_seed_dev_users_idempotent_in_debug(self) -> None:
        out = StringIO()
        call_command("seed_dev_users", stdout=out)
        self.assertEqual(User.objects.count(), 8)

        # Simulate completed first-login password change on pending users
        for username in ("clinic_pending", "doctor_pending", "pharmacy_pending"):
            user = User.objects.get(username=username)
            self.assertTrue(user.requires_password_change)
            user.set_password("New-Custom-Pass-987")
            user.must_change_password = False
            user.save(update_fields=["password", "must_change_password"])

        # Second run stays idempotent and resets pending users back to temp state
        call_command("seed_dev_users", stdout=StringIO())
        self.assertEqual(User.objects.count(), 8)
        for username in ("clinic_pending", "doctor_pending", "pharmacy_pending"):
            user = User.objects.get(username=username)
            self.assertTrue(user.must_change_password)
            self.assertTrue(user.check_password("Temp-Pass-123"))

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


class DoctorDetailApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role):
            return User.objects.create_user(
                username=name,
                email=f"{name}@retara.local",
                role_code=role,
                password="Fictional-Only!42",
                is_email_verified=True,
            )

        cls.patient = account("detail_patient", RoleCode.PATIENT)
        cls.admin = account("detail_admin", RoleCode.CLINIC_ADMIN)
        cls.clinic = Clinic.objects.create(admin_user=cls.admin, name="Example Eye Clinic")
        cls.other = Doctor.objects.create(
            user=account("detail_other", RoleCode.DOCTOR), clinic=cls.clinic
        )
        cls.user = account("detail_doctor", RoleCode.DOCTOR)
        cls.doctor = Doctor.objects.create(
            user=cls.user,
            clinic=cls.clinic,
            full_name="Dr. Example",
            specialty="Retina",
            city="Lahore",
            consultation_fee=Decimal("1250.50"),
            license_number="PRIVATE-EXAMPLE",
        )
        cls.url = reverse("doctor-detail", args=[cls.doctor.pk])

    def setUp(self):
        self.client.force_login(self.patient)

    def test_patient_sees_only_selected_public_profile_and_upcoming_windows(self):
        now = timezone.now()

        def slot(doctor, minutes):
            start = now + timedelta(minutes=minutes)
            return AvailabilitySlot.objects.create(
                doctor=doctor,
                slot_start=start,
                slot_end=start + timedelta(minutes=30),
            )

        slot(self.other, 60)
        later = slot(self.doctor, 90)
        first = slot(self.doctor, 0)
        past = slot(self.doctor, -60)
        with patch("accounts.views.timezone.now", return_value=now):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        expected = {
            "id": self.doctor.pk,
            "full_name": "Dr. Example",
            "clinic_id": self.clinic.pk,
            "clinic_name": "Example Eye Clinic",
            "specialty": "Retina",
            "city": "Lahore",
            "consultation_fee": "1250.50",
            "fee": "1250.50",
            "experience_years": None,
            "bio": "",
            "is_active": True,
            "availability": [
                {
                    "id": item.pk,
                    "slot_start": item.slot_start.isoformat(),
                    "slot_end": item.slot_end.isoformat(),
                }
                for item in (first, later)
            ],
        }
        self.assertEqual(response.json(), {"doctor": expected})

        search = self.client.get(reverse("doctor-list"), {"specialty": "Retina"})
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.json()["count"], 1)
        result = search.json()["results"][0]
        self.assertEqual(result["id"], self.doctor.pk)
        self.assertEqual(
            [s["id"] for s in result["availability"]], [past.pk, first.pk, later.pk]
        )

    def test_empty_and_already_started_schedule(self):
        self.assertEqual(self.client.get(self.url).json()["doctor"]["availability"], [])
        now = timezone.now()
        AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start=now - timedelta(minutes=5),
            slot_end=now + timedelta(minutes=25),
        )
        self.assertEqual(self.client.get(self.url).json()["doctor"]["availability"], [])

    def test_missing_and_inactive_profiles_are_indistinguishable(self):
        missing = self.client.get(reverse("doctor-detail", args=[0]))
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], "doctor_profile_not_found")
        for obj in (self.doctor, self.user, self.clinic, self.admin):
            with self.subTest(model=obj._meta.label, pk=obj.pk):
                row = type(obj).objects.filter(pk=obj.pk)
                row.update(is_active=False)
                response = self.client.get(self.url)
                row.update(is_active=True)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), missing.json())

    def test_directory_access_rules(self):
        anonymous = APIClient().get(self.url)
        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(anonymous.json()["code"], "not_authenticated")
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.admin.must_change_password = True
        blocked = self.client.get(self.url)
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["code"], "password_change_required")

    def test_expired_session_cannot_read_detail(self):
        Session.objects.filter(session_key=self.client.session.session_key).update(
            expire_date=timezone.now() - timedelta(minutes=1)
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "not_authenticated")

    def test_remaining_directory_roles_and_first_login_gate(self):
        for role in (RoleCode.DOCTOR, RoleCode.PHARMACY_USER, RoleCode.SUPER_ADMIN):
            with self.subTest(role=role):
                viewer = User.objects.create_user(
                    username=f"viewer_{role}",
                    email=f"viewer_{role}@retara.local",
                    role_code=role,
                    is_email_verified=True,
                    must_change_password=True,
                )
                self.client.force_login(viewer)
                if role != RoleCode.SUPER_ADMIN:
                    blocked = self.client.get(self.url)
                    self.assertEqual(blocked.status_code, 403)
                    self.assertEqual(blocked.json()["code"], "password_change_required")
                    viewer.must_change_password = False
                    viewer.save(update_fields=["must_change_password"])
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["doctor"]["id"], self.doctor.pk)

    def test_biography_experience_and_unset_fee(self):
        Doctor.objects.filter(pk=self.other.pk).update(
            bio="Example specialist biography.", experience_years=8
        )
        response = self.client.get(reverse("doctor-detail", args=[self.other.pk]))
        self.assertEqual(response.status_code, 200)
        profile = response.json()["doctor"]
        self.assertEqual(profile["bio"], "Example specialist biography.")
        self.assertEqual(profile["experience_years"], 8)
        self.assertIsNone(profile["consultation_fee"])
        self.assertIsNone(profile["fee"])

    def test_equal_start_times_are_ordered_by_slot_id(self):
        start = timezone.now() + timedelta(days=1)
        slots = [
            AvailabilitySlot.objects.create(
                doctor=self.doctor, slot_start=start, slot_end=start + timedelta(minutes=minutes)
            )
            for minutes in (60, 30)
        ]
        windows = self.client.get(self.url).json()["doctor"]["availability"]
        self.assertEqual([window["id"] for window in windows], [slot.pk for slot in slots])

    def test_filtered_second_page_links_to_selected_doctor(self):
        url = reverse("doctor-list")
        filters = {"q": "eye clinic", "name": "example", "specialty": "ret", "city": "lah"}
        Doctor.objects.filter(pk=self.other.pk).update(
            full_name="Dr. Different", specialty="Retina", city="Lahore"
        )
        ids = [self.doctor.pk]
        for index in range(10):
            doctor = Doctor.objects.create(
                user=User.objects.create_user(
                    username=f"page_{index}",
                    email=f"page_{index}@retara.local",
                    role_code=RoleCode.DOCTOR,
                ),
                clinic=self.clinic,
                full_name=f"Dr. Example {index}",
                specialty="Retina",
                city="Lahore",
            )
            ids.append(doctor.pk)

        first = self.client.get(url, filters).json()
        self.assertEqual(first["count"], 11)
        self.assertEqual([item["id"] for item in first["results"]], ids[:10])
        self.assertIsNotNone(first["next"])
        next_page = urlsplit(first["next"])
        self.assertEqual(next_page.path, url)
        second = self.client.get(f"{url}?{next_page.query}").json()
        self.assertIsNotNone(second["previous"])
        self.assertIsNone(second["next"])
        self.assertEqual([item["id"] for item in second["results"]], ids[10:])
        selected = second["results"][0]
        detail = self.client.get(reverse("doctor-detail", args=[selected["id"]]))
        self.assertEqual(detail.json()["doctor"], selected)
        self.assertEqual(self.client.get(url, {**filters, "page": 3}).status_code, 404)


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
        self.assertEqual(
            get_resp.json()["doctor"]["clinic_name"], "Lahore Retina Institute"
        )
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
                        "slot_start": "2027-02-20T09:00:00Z",
                        "slot_end": "2027-02-20T09:45:00Z",
                    },
                    {
                        "slot_start": "2027-02-20T10:00:00Z",
                        "slot_end": "2027-02-20T10:45:00Z",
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
        other_clinic = Clinic.objects.create(
            admin_user=other_admin, name="Other Clinic"
        )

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
                        "slot_start": "2027-02-20T09:00:00Z",
                        "slot_end": "2027-02-20T10:00:00Z",
                    },
                    {
                        "slot_start": "2027-02-20T09:30:00Z",
                        "slot_end": "2027-02-20T10:30:00Z",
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
        anon_patch = self.client.patch(
            self.me_profile_url, {"city": "Lahore"}, format="json"
        )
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
                        "slot_start": "2027-02-21T09:00:00Z",
                        "slot_end": "2027-02-21T09:45:00Z",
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


class DoctorAvailabilitySlotApiTests(APITestCase):
    slots_url = reverse("doctor-me-slots")

    @staticmethod
    def _detail_url(slot_id: int) -> str:
        return reverse("doctor-me-slot-detail", kwargs={"slot_id": slot_id})

    def setUp(self) -> None:
        self.password = "Str0ng-Passw0rd!"
        self.clinic_admin = User.objects.create_user(
            username="slot_clinic_admin",
            email="slot.clinic.admin@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic = Clinic.objects.create(
            admin_user=self.clinic_admin,
            name="Slot Test Eye Clinic",
            city="Lahore",
        )
        self.doctor_user = User.objects.create_user(
            username="slot_doctor_1",
            email="slot.doctor1@retara.local",
            password=self.password,
            full_name="Dr. Slot One",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.doctor = Doctor.objects.create(
            user=self.doctor_user,
            clinic=self.clinic,
            full_name="Dr. Slot One",
            specialty="Retina",
            city="Lahore",
        )
        self.other_doctor_user = User.objects.create_user(
            username="slot_doctor_2",
            email="slot.doctor2@retara.local",
            password=self.password,
            full_name="Dr. Slot Two",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.other_doctor = Doctor.objects.create(
            user=self.other_doctor_user,
            clinic=self.clinic,
            full_name="Dr. Slot Two",
            specialty="Glaucoma",
            city="Lahore",
        )
        self.patient_user = User.objects.create_user(
            username="slot_patient",
            email="slot.patient@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )

    def test_authorization_enforcement(self) -> None:
        anon_get = self.client.get(self.slots_url)
        self.assertEqual(anon_get.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(anon_get.json()["code"], "not_authenticated")

        anon_post = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-01T09:00:00Z",
                "slot_end": "2027-02-01T10:00:00Z",
            },
            format="json",
        )
        self.assertEqual(anon_post.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.patient_user)
        patient_get = self.client.get(self.slots_url)
        self.assertEqual(patient_get.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(patient_get.json()["code"], "forbidden")

        patient_post = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-01T09:00:00Z",
                "slot_end": "2027-02-01T10:00:00Z",
            },
            format="json",
        )
        self.assertEqual(patient_post.status_code, status.HTTP_403_FORBIDDEN)

        pending_doc = User.objects.create_user(
            username="slot_pending_doc",
            email="slot.pending@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
            must_change_password=True,
        )
        self.client.force_authenticate(user=pending_doc)
        pending_resp = self.client.get(self.slots_url)
        self.assertEqual(pending_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(pending_resp.json()["code"], "password_change_required")

    def test_list_returns_only_own_slots_ordered_by_start_and_id(self) -> None:
        late_slot = AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start="2027-02-01T14:00:00Z",
            slot_end="2027-02-01T15:00:00Z",
        )
        early_slot = AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start="2027-02-01T09:00:00Z",
            slot_end="2027-02-01T10:00:00Z",
        )
        other_slot = AvailabilitySlot.objects.create(
            doctor=self.other_doctor,
            slot_start="2027-02-01T08:00:00Z",
            slot_end="2027-02-01T09:00:00Z",
        )

        self.client.force_authenticate(user=self.doctor_user)
        resp = self.client.get(self.slots_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        slots = resp.json()["slots"]
        self.assertEqual([item["id"] for item in slots], [early_slot.id, late_slot.id])
        self.assertNotIn(other_slot.id, [item["id"] for item in slots])

    def test_create_slot_validation_and_overlap_rejection(self) -> None:
        self.client.force_authenticate(user=self.doctor_user)

        created = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-02T09:00:00Z",
                "slot_end": "2027-02-02T10:00:00Z",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        slot_id = created.json()["slot"]["id"]
        self.assertTrue(AvailabilitySlot.objects.filter(pk=slot_id, doctor=self.doctor).exists())

        # Invalid range (end <= start)
        invalid = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-02T12:00:00Z",
                "slot_end": "2027-02-02T11:00:00Z",
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(invalid.json()["code"], "invalid_availability")

        # Overlapping slot for the same doctor
        overlap = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-02T09:30:00Z",
                "slot_end": "2027-02-02T10:30:00Z",
            },
            format="json",
        )
        self.assertEqual(overlap.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(overlap.json()["code"], "overlapping_availability")

        # Adjacent slot (end == existing start) is allowed
        adjacent = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-02T10:00:00Z",
                "slot_end": "2027-02-02T11:00:00Z",
            },
            format="json",
        )
        self.assertEqual(adjacent.status_code, status.HTTP_201_CREATED)

    def test_edit_slot_self_non_collision_overlap_and_ownership(self) -> None:
        slot_a = AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start="2027-02-03T09:00:00Z",
            slot_end="2027-02-03T10:00:00Z",
        )
        AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start="2027-02-03T11:00:00Z",
            slot_end="2027-02-03T12:00:00Z",
        )
        foreign_slot = AvailabilitySlot.objects.create(
            doctor=self.other_doctor,
            slot_start="2027-02-03T09:00:00Z",
            slot_end="2027-02-03T10:00:00Z",
        )

        self.client.force_authenticate(user=self.doctor_user)

        # Partial PATCH extending slot_a within its own window (does not collide with itself)
        self_edit = self.client.patch(
            self._detail_url(slot_a.id),
            {"slot_end": "2027-02-03T10:30:00Z"},
            format="json",
        )
        self.assertEqual(self_edit.status_code, status.HTTP_200_OK)
        from datetime import datetime

        self.assertEqual(
            datetime.fromisoformat(self_edit.json()["slot"]["slot_end"]),
            datetime.fromisoformat("2027-02-03T10:30:00+00:00"),
        )

        # PUT updating both start and end
        full_put = self.client.put(
            self._detail_url(slot_a.id),
            {
                "slot_start": "2027-02-03T08:30:00Z",
                "slot_end": "2027-02-03T10:00:00Z",
            },
            format="json",
        )
        self.assertEqual(full_put.status_code, status.HTTP_200_OK)

        # Invalid range
        bad_range = self.client.patch(
            self._detail_url(slot_a.id),
            {"slot_end": "2027-02-03T08:00:00Z"},
            format="json",
        )
        self.assertEqual(bad_range.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(bad_range.json()["code"], "invalid_availability")

        # Overlap with slot_b (11:00 - 12:00)
        overlap_edit = self.client.patch(
            self._detail_url(slot_a.id),
            {"slot_end": "2027-02-03T11:30:00Z"},
            format="json",
        )
        self.assertEqual(overlap_edit.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(overlap_edit.json()["code"], "overlapping_availability")

        # Ownership & missing slot checks -> 404 slot_not_found
        foreign_edit = self.client.patch(
            self._detail_url(foreign_slot.id),
            {"slot_end": "2027-02-03T10:30:00Z"},
            format="json",
        )
        self.assertEqual(foreign_edit.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(foreign_edit.json()["code"], "slot_not_found")

        missing_edit = self.client.patch(
            self._detail_url(999999),
            {"slot_end": "2027-02-03T10:30:00Z"},
            format="json",
        )
        self.assertEqual(missing_edit.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(missing_edit.json()["code"], "slot_not_found")

    def test_delete_slot_and_ownership_checks(self) -> None:
        own_slot = AvailabilitySlot.objects.create(
            doctor=self.doctor,
            slot_start="2027-02-04T09:00:00Z",
            slot_end="2027-02-04T10:00:00Z",
        )
        foreign_slot = AvailabilitySlot.objects.create(
            doctor=self.other_doctor,
            slot_start="2027-02-04T09:00:00Z",
            slot_end="2027-02-04T10:00:00Z",
        )

        self.client.force_authenticate(user=self.doctor_user)

        del_foreign = self.client.delete(self._detail_url(foreign_slot.id))
        self.assertEqual(del_foreign.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(del_foreign.json()["code"], "slot_not_found")
        self.assertTrue(AvailabilitySlot.objects.filter(pk=foreign_slot.id).exists())

        del_missing = self.client.delete(self._detail_url(999999))
        self.assertEqual(del_missing.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(del_missing.json()["code"], "slot_not_found")

        del_own = self.client.delete(self._detail_url(own_slot.id))
        self.assertEqual(del_own.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(AvailabilitySlot.objects.filter(pk=own_slot.id).exists())

    def test_rejects_slots_under_45_minutes_and_past_start_times(self) -> None:
        self.client.force_authenticate(user=self.doctor_user)
        now = timezone.now()
        past_start = (now - timedelta(hours=1)).isoformat()
        past_end = now.isoformat()

        # POST: under 45 minutes (30 min) -> 400 invalid_availability
        short_post = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-05T09:00:00Z",
                "slot_end": "2027-02-05T09:30:00Z",
            },
            format="json",
        )
        self.assertEqual(short_post.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(short_post.json()["code"], "invalid_availability")

        # POST: past start time -> 400 invalid_availability
        past_post = self.client.post(
            self.slots_url,
            {
                "slot_start": past_start,
                "slot_end": past_end,
            },
            format="json",
        )
        self.assertEqual(past_post.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(past_post.json()["code"], "invalid_availability")

        # POST: exact 45-minute future slot succeeds -> 201
        valid_post = self.client.post(
            self.slots_url,
            {
                "slot_start": "2027-02-05T09:00:00Z",
                "slot_end": "2027-02-05T09:45:00Z",
            },
            format="json",
        )
        self.assertEqual(valid_post.status_code, status.HTTP_201_CREATED)
        slot_id = valid_post.json()["slot"]["id"]

        # PATCH: under 45 minutes (30 min) -> 400 invalid_availability
        short_patch = self.client.patch(
            self._detail_url(slot_id),
            {"slot_end": "2027-02-05T09:30:00Z"},
            format="json",
        )
        self.assertEqual(short_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(short_patch.json()["code"], "invalid_availability")

        # PUT: under 45 minutes -> 400 invalid_availability
        short_put = self.client.put(
            self._detail_url(slot_id),
            {
                "slot_start": "2027-02-05T09:00:00Z",
                "slot_end": "2027-02-05T09:44:00Z",
            },
            format="json",
        )
        self.assertEqual(short_put.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(short_put.json()["code"], "invalid_availability")

        # PATCH & PUT: past start time -> 400 invalid_availability
        past_patch = self.client.patch(
            self._detail_url(slot_id),
            {"slot_start": past_start},
            format="json",
        )
        self.assertEqual(past_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(past_patch.json()["code"], "invalid_availability")

        past_put = self.client.put(
            self._detail_url(slot_id),
            {
                "slot_start": past_start,
                "slot_end": past_end,
            },
            format="json",
        )
        self.assertEqual(past_put.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(past_put.json()["code"], "invalid_availability")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ClinicDoctorCreateTests(APITestCase):
    url = reverse("clinic-doctor-create")

    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "Str0ng-Passw0rd!"
        self.clinic_admin = User.objects.create_user(
            username="clinic_admin_actor",
            email="clinic.actor@retara.local",
            password=self.password,
            full_name="Clinic Admin One",
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic = Clinic.objects.create(
            admin_user=self.clinic_admin,
            name="Lahore Retina Centre",
            city="Lahore",
            is_active=True,
        )
        self.other_clinic_admin = User.objects.create_user(
            username="other_clinic_actor",
            email="other.clinic.actor@retara.local",
            password=self.password,
            full_name="Other Clinic Admin",
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.other_clinic = Clinic.objects.create(
            admin_user=self.other_clinic_admin,
            name="Karachi Eye Clinic",
            city="Karachi",
            is_active=True,
        )

    def _logged_in_clinic_admin_client(
        self, actor: User | None = None
    ) -> tuple[APIClient, str]:
        target = actor or self.clinic_admin
        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get(reverse("auth-csrf"))
        self.assertEqual(csrf_resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf_token = client.cookies["csrftoken"].value
        login_resp = client.post(
            reverse("auth-login"),
            {"identifier": target.username, "password": self.password},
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

    def test_clinic_admin_creates_doctor_assigns_role_clinic_and_emails_credentials(
        self,
    ) -> None:
        from .serializers import check_password_strength

        client, csrf = self._logged_in_clinic_admin_client()
        resp = client.post(
            self.url,
            {
                "email": "  Dr.Ayesha.Malik@Retara.Local  ",
                "username": "  dr_ayesha_malik  ",
                "full_name": "  Dr. Ayesha Malik  ",
                "specialty": "  Vitreoretinal Surgery  ",
                "city": "  Lahore  ",
                "consultation_fee": "2500.00",
                "license_number": "  PMDC-77889  ",
                "experience_years": 7,
                "bio": "  Retina specialist.  ",
                "role": RoleCode.SUPER_ADMIN,
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        body = resp.json()
        self.assertEqual(body["code"], "account_created")
        self.assertEqual(body["user"]["username"], "dr_ayesha_malik")
        self.assertEqual(body["user"]["email"], "dr.ayesha.malik@retara.local")
        self.assertEqual(body["user"]["full_name"], "Dr. Ayesha Malik")
        self.assertEqual(body["user"]["role"], RoleCode.DOCTOR)
        self.assertTrue(body["user"]["must_change_password"])
        self.assertNotIn("password", body["user"])

        self.assertEqual(body["doctor"]["clinic_id"], self.clinic.id)
        self.assertEqual(body["doctor"]["clinic_name"], "Lahore Retina Centre")
        self.assertEqual(body["doctor"]["full_name"], "Dr. Ayesha Malik")
        self.assertEqual(body["doctor"]["specialty"], "Vitreoretinal Surgery")
        self.assertEqual(body["doctor"]["city"], "Lahore")
        self.assertEqual(body["doctor"]["consultation_fee"], "2500.00")
        self.assertEqual(body["doctor"]["license_number"], "PMDC-77889")
        self.assertEqual(body["doctor"]["experience_years"], 7)
        self.assertEqual(body["doctor"]["bio"], "Retina specialist.")
        self.assertTrue(body["doctor"]["is_active"])
        self.assertNotIn("password", body["doctor"])

        created_user = User.objects.get(email="dr.ayesha.malik@retara.local")
        self.assertEqual(created_user.role.code, RoleCode.DOCTOR)
        self.assertEqual(created_user.created_by_id, self.clinic_admin.id)
        self.assertTrue(created_user.is_active)
        self.assertTrue(created_user.is_email_verified)
        self.assertTrue(created_user.must_change_password)

        doctor = Doctor.objects.get(user=created_user)
        self.assertEqual(doctor.id, body["doctor"]["id"])
        self.assertEqual(doctor.clinic_id, self.clinic.id)
        self.assertEqual(doctor.full_name, "Dr. Ayesha Malik")
        self.assertTrue(doctor.is_active)

        self.assertEqual(len(mail.outbox), 1)
        email_msg = mail.outbox[0]
        self.assertEqual(email_msg.to, ["dr.ayesha.malik@retara.local"])
        self.assertIn("Doctor", email_msg.body)
        self.assertIn("Lahore Retina Centre", email_msg.body)
        self.assertIn("Username: dr_ayesha_malik", email_msg.body)
        self.assertIn("Email: dr.ayesha.malik@retara.local", email_msg.body)
        self.assertIn("/login", email_msg.body)

        temp_password = self._extract_temp_password(email_msg.body)
        check_password_strength(temp_password)
        self.assertTrue(created_user.check_password(temp_password))
        self.assertNotIn(temp_password, resp.content.decode("utf-8"))

        # Verify the provisioned doctor can sign in and is gated by must_change_password.
        doc_client = APIClient(enforce_csrf_checks=True)
        doc_client.get(reverse("auth-csrf"))
        login_resp = doc_client.post(
            reverse("auth-login"),
            {"identifier": "dr_ayesha_malik", "password": temp_password},
            format="json",
            HTTP_X_CSRFTOKEN=doc_client.cookies["csrftoken"].value,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.json()["user"]["role"], RoleCode.DOCTOR)
        self.assertTrue(login_resp.json()["user"]["must_change_password"])

        me_resp = doc_client.get(reverse("auth-me"))
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(me_resp.json()["user"]["must_change_password"])

        audit_entry = AuditLog.objects.get(
            action=AuditLog.Action.ACCOUNT_CREATED,
            entity_type="user",
            entity_id=created_user.id,
        )
        self.assertEqual(audit_entry.actor_user_id, self.clinic_admin.id)
        self.assertEqual(audit_entry.ip_address, "127.0.0.1")
        self.assertEqual(
            audit_entry.changes,
            {
                "username": "dr_ayesha_malik",
                "email": "dr.ayesha.malik@retara.local",
                "role": RoleCode.DOCTOR,
                "organization_type": "clinic",
                "organization_id": self.clinic.id,
                "organization_name": "Lahore Retina Centre",
                "doctor_id": doctor.id,
                "must_change_password": True,
            },
        )
        self.assertNotIn(temp_password, repr(audit_entry.changes))
        self.assertNotIn("password", audit_entry.changes)

    def test_clinic_admin_creates_doctor_with_required_fields_only(self) -> None:
        client, csrf = self._logged_in_clinic_admin_client()
        resp = client.post(
            self.url,
            {
                "email": "dr.bilal@retara.local",
                "username": "dr_bilal",
                "full_name": "Dr. Bilal Ahmed",
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        body = resp.json()
        self.assertEqual(body["user"]["role"], RoleCode.DOCTOR)
        self.assertTrue(body["user"]["must_change_password"])
        self.assertEqual(body["doctor"]["clinic_id"], self.clinic.id)
        self.assertEqual(body["doctor"]["specialty"], "")
        self.assertIsNone(body["doctor"]["consultation_fee"])
        self.assertEqual(len(mail.outbox), 1)

    def test_duplicate_email_case_insensitive_rejected_without_orphans(self) -> None:
        User.objects.create_user(
            username="existing_doc_email",
            email="taken.doc@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
        )
        self.client.force_authenticate(user=self.clinic_admin)

        resp = self.client.post(
            self.url,
            {
                "email": "TAKEN.Doc@Retara.Local",
                "username": "fresh_doc_username",
                "full_name": "Dr. Duplicate Email",
            },
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "email_taken")
        self.assertFalse(User.objects.filter(username="fresh_doc_username").exists())
        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_duplicate_username_rejected_without_orphans(self) -> None:
        User.objects.create_user(
            username="taken_doc_username",
            email="other.taken@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
        )
        self.client.force_authenticate(user=self.clinic_admin)

        resp = self.client.post(
            self.url,
            {
                "email": "fresh.doc@retara.local",
                "username": "  taken_doc_username  ",
                "full_name": "Dr. Duplicate Username",
            },
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "username_taken")
        self.assertFalse(User.objects.filter(email="fresh.doc@retara.local").exists())
        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_inputs_rejected_with_validation_error(self) -> None:
        self.client.force_authenticate(user=self.clinic_admin)
        invalid_payloads = [
            {"username": "doc_no_email", "full_name": "Dr. Missing Email"},
            {
                "email": "not-an-email",
                "username": "doc_bad_email",
                "full_name": "Dr. Bad",
            },
            {"email": "doc.nouser@retara.local", "full_name": "Dr. Missing User"},
            {
                "email": "doc.blankuser@retara.local",
                "username": "   ",
                "full_name": "Dr. Blank",
            },
            {"email": "doc.noname@retara.local", "username": "doc_noname"},
            {
                "email": "doc.blankname@retara.local",
                "username": "doc_blankname",
                "full_name": "   ",
            },
            {
                "email": "doc.negfee@retara.local",
                "username": "doc_negfee",
                "full_name": "Dr. Neg Fee",
                "consultation_fee": "-5.00",
            },
            {
                "email": "doc.badexp@retara.local",
                "username": "doc_badexp",
                "full_name": "Dr. Bad Exp",
                "experience_years": 99,
            },
        ]
        for idx, payload in enumerate(invalid_payloads):
            with self.subTest(case=idx):
                resp = self.client.post(self.url, payload, format="json")
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(resp.json()["code"], "validation_error")

        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_unauthenticated_and_missing_csrf_rejected(self) -> None:
        anon_resp = self.client.post(
            self.url,
            {
                "email": "anon.doc@retara.local",
                "username": "anon_doc",
                "full_name": "Dr. Anonymous",
            },
            format="json",
        )
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(anon_resp.json()["code"], "not_authenticated")

        # Missing CSRF token with an authenticated session is rejected with 403.
        csrf_client, csrf = self._logged_in_clinic_admin_client()
        no_csrf_resp = csrf_client.post(
            self.url,
            {
                "email": "nocsrf.doc@retara.local",
                "username": "nocsrf_doc",
                "full_name": "Dr. No CSRF",
            },
            format="json",
        )
        self.assertEqual(no_csrf_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(no_csrf_resp.json()["code"], "forbidden")
        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_non_clinic_admin_roles_rejected_with_403(self) -> None:
        forbidden_roles = (
            RoleCode.SUPER_ADMIN,
            RoleCode.DOCTOR,
            RoleCode.PHARMACY_USER,
            RoleCode.PATIENT,
        )
        for role_code in forbidden_roles:
            with self.subTest(role=role_code):
                actor = User.objects.create_user(
                    username=f"non_ca_{role_code}",
                    email=f"non.ca.{role_code}@retara.local",
                    password=self.password,
                    role_code=role_code,
                    is_email_verified=True,
                )
                self.client.force_authenticate(user=actor)
                resp = self.client.post(
                    self.url,
                    {
                        "email": f"target.doc.{role_code}@retara.local",
                        "username": f"target_doc_{role_code}",
                        "full_name": "Dr. Unauthorized",
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "forbidden")
                self.assertFalse(
                    User.objects.filter(username=f"target_doc_{role_code}").exists()
                )
        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_cross_clinic_override_rejected_and_missing_or_inactive_clinic_blocked(
        self,
    ) -> None:
        self.client.force_authenticate(user=self.clinic_admin)

        for bad_override in (
            {"clinic_id": self.other_clinic.id},
            {"clinic": self.other_clinic.id},
            {"clinic_id": str(self.other_clinic.id)},
            {"clinic_id": True},
            {"clinic_id": False},
            {"clinic": True},
            {"clinic_id": self.clinic.id + 0.5},
            {"clinic_id": float(self.clinic.id)},
            {"clinic": self.clinic.id + 0.25},
            {"clinic_id": f"{self.clinic.id}.5"},
            {"clinic_id": f"{self.clinic.id}.0"},
            {"clinic_id": "invalid-id"},
            {"clinic_id": "   "},
            {"clinic_id": "1e0"},
            {"clinic_id": "²"},
            {"clinic_id": [self.clinic.id]},
            {"clinic": {"id": self.clinic.id}},
        ):
            with self.subTest(override=bad_override):
                payload = {
                    "email": "cross.clinic.doc@retara.local",
                    "username": "cross_clinic_doc",
                    "full_name": "Dr. Cross Clinic",
                    **bad_override,
                }
                resp = self.client.post(self.url, payload, format="json")
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "forbidden")

        self.assertEqual(Doctor.objects.count(), 0)
        self.assertFalse(User.objects.filter(username="cross_clinic_doc").exists())

        # Matching own clinic_id is allowed and stays bound to own clinic.
        own_resp = self.client.post(
            self.url,
            {
                "email": "own.clinic.doc@retara.local",
                "username": "own_clinic_doc",
                "full_name": "Dr. Own Clinic",
                "clinic_id": self.clinic.id,
            },
            format="json",
        )
        self.assertEqual(own_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(own_resp.json()["doctor"]["clinic_id"], self.clinic.id)

        own_str_resp = self.client.post(
            self.url,
            {
                "email": "own.clinic.str.doc@retara.local",
                "username": "own_clinic_str_doc",
                "full_name": "Dr. Own Clinic String",
                "clinic": str(self.clinic.id),
            },
            format="json",
        )
        self.assertEqual(own_str_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(own_str_resp.json()["doctor"]["clinic_id"], self.clinic.id)

        # Clinic admin without a Clinic row is rejected.
        homeless_admin = User.objects.create_user(
            username="homeless_clinic_admin",
            email="homeless.admin@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=homeless_admin)
        homeless_resp = self.client.post(
            self.url,
            {
                "email": "homeless.doc@retara.local",
                "username": "homeless_doc",
                "full_name": "Dr. Homeless",
            },
            format="json",
        )
        self.assertEqual(homeless_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(homeless_resp.json()["code"], "clinic_not_found")

        # Inactive clinic cannot provision doctors.
        self.other_clinic.is_active = False
        self.other_clinic.save(update_fields=["is_active", "updated_at"])
        self.client.force_authenticate(user=self.other_clinic_admin)
        inactive_resp = self.client.post(
            self.url,
            {
                "email": "inactive.clinic.doc@retara.local",
                "username": "inactive_clinic_doc",
                "full_name": "Dr. Inactive Clinic",
            },
            format="json",
        )
        self.assertEqual(inactive_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(inactive_resp.json()["code"], "forbidden")

    def test_email_dispatch_failure_rolls_back_user_doctor_and_audit_log(self) -> None:
        self.client.force_authenticate(user=self.clinic_admin)
        initial_user_count = User.objects.count()

        with patch("accounts.views.send_mail", side_effect=RuntimeError("SMTP down")):
            resp = self.client.post(
                self.url,
                {
                    "email": "rollback.doc@retara.local",
                    "username": "rollback_doc",
                    "full_name": "Dr. Rollback",
                },
                format="json",
            )

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(resp.json()["code"], "email_delivery_failed")
        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertEqual(Doctor.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)


class ClinicDoctorListTests(APITestCase):
    url = reverse("clinic-doctor-create")

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.clinic_admin = User.objects.create_user(
            username="list_clinic_admin",
            email="list.clinic@retara.local",
            password=self.password,
            full_name="List Clinic Admin",
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.clinic = Clinic.objects.create(
            admin_user=self.clinic_admin,
            name="Lahore Retina Centre",
            city="Lahore",
            is_active=True,
        )
        self.other_admin = User.objects.create_user(
            username="other_list_admin",
            email="other.list@retara.local",
            password=self.password,
            full_name="Other List Admin",
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.other_clinic = Clinic.objects.create(
            admin_user=self.other_admin,
            name="Karachi Eye Clinic",
            city="Karachi",
            is_active=True,
        )

    def _create_doctor(
        self,
        *,
        clinic: Clinic,
        username: str,
        email: str,
        full_name: str,
        specialty: str = "",
        license_number: str = "",
        doctor_active: bool = True,
        user_active: bool = True,
        must_change_password: bool = False,
    ) -> Doctor:
        user = User.objects.create_user(
            username=username,
            email=email,
            password=self.password,
            full_name=full_name,
            role_code=RoleCode.DOCTOR,
            is_active=user_active,
            is_email_verified=True,
            must_change_password=must_change_password,
        )
        return Doctor.objects.create(
            user=user,
            clinic=clinic,
            full_name=full_name,
            specialty=specialty,
            license_number=license_number,
            is_active=doctor_active,
        )

    def test_empty_clinic_roster_returns_zero_summary_and_empty_results(self) -> None:
        self.client.force_authenticate(user=self.clinic_admin)
        resp = self.client.get(self.url)

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()
        self.assertEqual(body["clinic"]["id"], self.clinic.id)
        self.assertEqual(body["clinic"]["name"], "Lahore Retina Centre")
        self.assertEqual(
            body["summary"],
            {
                "total_doctors": 0,
                "active_accounts": 0,
                "pending_password_change": 0,
                "inactive_accounts": 0,
                "specialties_count": 0,
                "specialties": [],
            },
        )
        self.assertEqual(body["count"], 0)
        self.assertEqual(body["results"], [])

    def test_clinic_admin_lists_own_clinic_doctors_with_status_availability_and_filters(
        self,
    ) -> None:
        doc_ready = self._create_doctor(
            clinic=self.clinic,
            username="dr_sara_ready",
            email="sara.ready@retara.local",
            full_name="Dr. Sara Ahmed",
            specialty="Retina Specialist",
            license_number="PMDC-11111",
            doctor_active=True,
            user_active=True,
            must_change_password=False,
        )
        AvailabilitySlot.objects.create(
            doctor=doc_ready,
            slot_start="2026-12-20T09:00:00Z",
            slot_end="2026-12-20T12:00:00Z",
        )
        doc_pending = self._create_doctor(
            clinic=self.clinic,
            username="dr_bilal_pending",
            email="bilal.pending@retara.local",
            full_name="Dr. Bilal Tariq",
            specialty="Glaucoma Specialist",
            license_number="PMDC-22222",
            doctor_active=True,
            user_active=True,
            must_change_password=True,
        )
        doc_inactive = self._create_doctor(
            clinic=self.clinic,
            username="dr_omar_inactive",
            email="omar.inactive@retara.local",
            full_name="Dr. Omar Farooq",
            specialty="Retina Specialist",
            doctor_active=False,
            user_active=True,
            must_change_password=False,
        )
        # Other clinic doctor must never be exposed.
        self._create_doctor(
            clinic=self.other_clinic,
            username="dr_karachi_hidden",
            email="karachi.hidden@retara.local",
            full_name="Dr. Hidden Karachi",
            specialty="Pediatric Ophthalmology",
        )

        self.client.force_authenticate(user=self.clinic_admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()

        self.assertEqual(body["count"], 3)
        self.assertEqual(
            body["summary"],
            {
                "total_doctors": 3,
                "active_accounts": 2,
                "pending_password_change": 1,
                "inactive_accounts": 1,
                "specialties_count": 2,
                "specialties": ["Glaucoma Specialist", "Retina Specialist"],
            },
        )
        returned_ids = [item["id"] for item in body["results"]]
        self.assertEqual(
            returned_ids,
            [doc_ready.id, doc_pending.id, doc_inactive.id],
        )

        first = body["results"][0]
        self.assertEqual(first["email"], "sara.ready@retara.local")
        self.assertEqual(first["username"], "dr_sara_ready")
        self.assertEqual(first["specialty"], "Retina Specialist")
        self.assertEqual(first["license_number"], "PMDC-11111")
        self.assertTrue(first["is_active"])
        self.assertTrue(first["user_is_active"])
        self.assertFalse(first["must_change_password"])
        self.assertEqual(len(first["availability"]), 1)

        # Ensure no credential or sensitive fields leak.
        raw_payload = resp.content.decode("utf-8")
        self.assertNotIn("Dr. Hidden Karachi", raw_payload)
        self.assertNotIn(self.password, raw_payload)
        for item in body["results"]:
            for forbidden_key in ("password", "token", "failed_login_attempts"):
                self.assertNotIn(forbidden_key, item)

        # Filter by q (name / email / specialty), specialty, and status while keeping clinic summary intact.
        by_query = self.client.get(f"{self.url}?q=bilal.pending")
        self.assertEqual(
            [item["id"] for item in by_query.json()["results"]], [doc_pending.id]
        )
        self.assertEqual(by_query.json()["summary"]["total_doctors"], 3)

        by_specialty = self.client.get(f"{self.url}?specialty=Retina%20Specialist")
        self.assertEqual(
            [item["id"] for item in by_specialty.json()["results"]],
            [doc_ready.id, doc_inactive.id],
        )

        by_pending = self.client.get(f"{self.url}?status=pending_password_change")
        self.assertEqual(
            [item["id"] for item in by_pending.json()["results"]], [doc_pending.id]
        )

        by_active = self.client.get(f"{self.url}?status=active")
        self.assertEqual(
            [item["id"] for item in by_active.json()["results"]], [doc_ready.id]
        )

        by_inactive = self.client.get(f"{self.url}?status=inactive")
        self.assertEqual(
            [item["id"] for item in by_inactive.json()["results"]], [doc_inactive.id]
        )

    def test_unauthenticated_and_non_clinic_admin_rejected_on_get(self) -> None:
        anon_resp = self.client.get(self.url)
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(anon_resp.json()["code"], "not_authenticated")

        for role_code in (
            RoleCode.SUPER_ADMIN,
            RoleCode.DOCTOR,
            RoleCode.PHARMACY_USER,
            RoleCode.PATIENT,
        ):
            with self.subTest(role=role_code):
                actor = User.objects.create_user(
                    username=f"list_non_ca_{role_code}",
                    email=f"list.non.ca.{role_code}@retara.local",
                    password=self.password,
                    role_code=role_code,
                    is_email_verified=True,
                )
                self.client.force_authenticate(user=actor)
                resp = self.client.get(self.url)
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "forbidden")

    def test_cross_clinic_isolation_and_missing_or_inactive_clinic_on_get(self) -> None:
        self._create_doctor(
            clinic=self.other_clinic,
            username="other_clinic_doc_isolated",
            email="isolated@retara.local",
            full_name="Dr. Isolated",
        )
        self.client.force_authenticate(user=self.clinic_admin)

        for bad_param in (
            f"clinic_id={self.other_clinic.id}",
            f"clinic={self.other_clinic.id}",
            "clinic_id=invalid",
            "clinic_id=true",
        ):
            with self.subTest(param=bad_param):
                resp = self.client.get(f"{self.url}?{bad_param}")
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "forbidden")

        # Matching own clinic_id returns only own clinic doctors (empty here).
        own_resp = self.client.get(f"{self.url}?clinic_id={self.clinic.id}")
        self.assertEqual(own_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(own_resp.json()["results"], [])

        # Missing clinic returns 400 clinic_not_found.
        homeless_admin = User.objects.create_user(
            username="list_homeless_admin",
            email="list.homeless@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=homeless_admin)
        homeless_resp = self.client.get(self.url)
        self.assertEqual(homeless_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(homeless_resp.json()["code"], "clinic_not_found")

        # Inactive clinic returns 403 forbidden.
        self.other_clinic.is_active = False
        self.other_clinic.save(update_fields=["is_active", "updated_at"])
        self.client.force_authenticate(user=self.other_admin)
        inactive_resp = self.client.get(self.url)
        self.assertEqual(inactive_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(inactive_resp.json()["code"], "forbidden")

    def test_pagination_preserves_full_clinic_summary_totals(self) -> None:
        for idx in range(12):
            self._create_doctor(
                clinic=self.clinic,
                username=f"paginated_doc_{idx:02d}",
                email=f"paginated.{idx:02d}@retara.local",
                full_name=f"Dr. Paginated {idx:02d}",
                specialty=(
                    "General Ophthalmology" if idx % 2 == 0 else "Glaucoma Specialist"
                ),
                must_change_password=idx < 3,
            )

        self.client.force_authenticate(user=self.clinic_admin)
        page1 = self.client.get(f"{self.url}?page=1")
        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        p1_data = page1.json()
        self.assertEqual(p1_data["count"], 12)
        self.assertEqual(len(p1_data["results"]), 10)
        self.assertIsNotNone(p1_data["next"])
        self.assertEqual(p1_data["summary"]["total_doctors"], 12)
        self.assertEqual(p1_data["summary"]["pending_password_change"], 3)
        self.assertEqual(p1_data["summary"]["specialties_count"], 2)

        page2 = self.client.get(f"{self.url}?page=2")
        self.assertEqual(page2.status_code, status.HTTP_200_OK)
        p2_data = page2.json()
        self.assertEqual(len(p2_data["results"]), 2)
        self.assertEqual(p2_data["summary"]["total_doctors"], 12)


class ForcedPasswordChangeTests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.temp_password = "Temp-Pass-123"
        self.new_password = "My-Secure-EyeCare-99"
        self.csrf_url = reverse("auth-csrf")
        self.login_url = reverse("auth-login")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")
        self.change_url = reverse("auth-change-password")

    def _create_user(
        self,
        username: str,
        email: str,
        role_code: str,
        *,
        must_change_password: bool = True,
    ) -> User:
        return User.objects.create_user(
            username=username,
            email=email,
            password=self.temp_password,
            full_name=username.replace("_", " ").title(),
            role_code=role_code,
            is_active=True,
            is_email_verified=True,
            must_change_password=must_change_password,
        )

    def _login_csrf(
        self, identifier: str, password: str
    ) -> tuple[APIClient, str, dict]:
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get(self.csrf_url).status_code, status.HTTP_204_NO_CONTENT)
        csrf_token = client.cookies["csrftoken"].value
        resp = client.post(
            self.login_url,
            {"identifier": identifier, "password": password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        return client, client.cookies["csrftoken"].value, resp.json()

    def test_eligible_roles_gated_until_password_changed(self) -> None:
        gated_roles = (
            (RoleCode.CLINIC_ADMIN, "gate_clinic", "gate.clinic@retara.local"),
            (RoleCode.DOCTOR, "gate_doctor", "gate.doctor@retara.local"),
            (RoleCode.PHARMACY_USER, "gate_pharmacy", "gate.pharmacy@retara.local"),
        )
        protected_gets = (
            reverse("workspace-patient"),
            reverse("workspace-doctor"),
            reverse("workspace-clinic-admin"),
            reverse("workspace-pharmacy"),
            reverse("workspace-super-admin"),
            reverse("doctor-list"),
            reverse("clinic-list"),
            reverse("clinic-doctor-create"),
            reverse("doctor-me-profile"),
        )

        for role_code, username, email in gated_roles:
            with self.subTest(role=role_code):
                self._create_user(username, email, role_code, must_change_password=True)
                client, csrf_token, login_data = self._login_csrf(
                    username, self.temp_password
                )
                self.assertTrue(login_data["user"]["must_change_password"])

                # Allowed: /api/auth/csrf/, /api/auth/me/
                self.assertEqual(
                    client.get(self.csrf_url).status_code, status.HTTP_204_NO_CONTENT
                )
                me_resp = client.get(self.me_url)
                self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
                self.assertTrue(me_resp.json()["user"]["must_change_password"])

                # Blocked: every protected GET & POST endpoint returns 403 password_change_required
                for url in protected_gets:
                    resp = client.get(url)
                    self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, msg=url)
                    self.assertEqual(resp.json()["code"], "password_change_required")

                admin_post = client.post(
                    reverse("admin-account-create"),
                    {},
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf_token,
                )
                self.assertEqual(admin_post.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(admin_post.json()["code"], "password_change_required")

                # Allowed: logout works even while pending
                logout_resp = client.post(
                    self.logout_url, HTTP_X_CSRFTOKEN=csrf_token
                )
                self.assertEqual(logout_resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_successful_password_change_clears_flag_rotates_session_and_audits(
        self,
    ) -> None:
        user = self._create_user(
            "pending_doc",
            "pending.doc@retara.local",
            RoleCode.DOCTOR,
            must_change_password=True,
        )
        client, csrf_token, _ = self._login_csrf("pending_doc", self.temp_password)
        old_session_key = client.cookies["sessionid"].value

        # Gate query count: 1) django_session SELECT, 2) User+Role JOIN SELECT,
        # 3-5) django_session UPDATE + SAVEPOINT/RELEASE -> zero extra queries for gate
        with self.assertNumQueries(5):
            gated_resp = client.get(reverse("doctor-list"))
        self.assertEqual(gated_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(gated_resp.json()["code"], "password_change_required")

        change_resp = client.post(
            self.change_url,
            {
                "current_password": self.temp_password,
                "new_password": self.new_password,
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(change_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(change_resp.json()["user"]["must_change_password"])

        new_session_key = client.cookies["sessionid"].value
        self.assertNotEqual(new_session_key, old_session_key)
        self.assertFalse(Session.objects.filter(session_key=old_session_key).exists())

        # Current session stays valid and can now access protected endpoints
        self.assertEqual(client.get(self.me_url).status_code, status.HTTP_200_OK)
        self.assertEqual(
            client.get(reverse("workspace-doctor")).status_code, status.HTTP_200_OK
        )

        user.refresh_from_db()
        self.assertFalse(user.must_change_password)
        self.assertFalse(user.requires_password_change)

        # AuditLog recorded without any password
        audit = AuditLog.objects.filter(
            actor_user=user, action=AuditLog.Action.PASSWORD_CHANGED
        ).first()
        self.assertIsNotNone(audit)
        assert audit is not None
        self.assertEqual(audit.entity_type, "user")
        self.assertEqual(audit.entity_id, user.id)
        self.assertEqual(audit.changes, {"reason": "first_login"})
        serialized_changes = str(audit.changes)
        self.assertNotIn(self.temp_password, serialized_changes)
        self.assertNotIn(self.new_password, serialized_changes)

        # Old password fails; new password succeeds with must_change_password=False
        _, _, old_pw_data = self._login_csrf("pending_doc", self.temp_password)
        self.assertEqual(old_pw_data["code"], "invalid_credentials")

        _, _, new_pw_data = self._login_csrf("pending_doc", self.new_password)
        self.assertFalse(new_pw_data["user"]["must_change_password"])

        # Second change attempt is rejected (first time only)
        second_csrf = client.cookies["csrftoken"].value
        second_change = client.post(
            self.change_url,
            {
                "current_password": self.new_password,
                "new_password": "Another-Secure-Password-12",
            },
            format="json",
            HTTP_X_CSRFTOKEN=second_csrf,
        )
        self.assertEqual(second_change.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(second_change.json()["code"], "password_change_not_required")

    def test_wrong_current_password_keeps_flag_and_returns_400(self) -> None:
        user = self._create_user(
            "wrong_curr_clinic",
            "wrong.curr@retara.local",
            RoleCode.CLINIC_ADMIN,
            must_change_password=True,
        )
        client, csrf_token, _ = self._login_csrf(
            "wrong_curr_clinic", self.temp_password
        )
        resp = client.post(
            self.change_url,
            {
                "current_password": "Not-The-Temp-Password",
                "new_password": self.new_password,
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        data = resp.json()
        self.assertEqual(data["code"], "validation_error")
        self.assertIn("current_password", data["errors"])
        user.refresh_from_db()
        self.assertTrue(user.must_change_password)

    def test_weak_and_invalid_new_passwords_return_400_with_errors_list(self) -> None:
        user = self._create_user(
            "ahmed_clinic",
            "ahmed.clinic@retara.local",
            RoleCode.CLINIC_ADMIN,
            must_change_password=True,
        )
        client, csrf_token, _ = self._login_csrf("ahmed_clinic", self.temp_password)

        from django.conf import settings as django_settings

        bad_candidates = (
            ("short", "Abc!" + "x" * (django_settings.PASSWORD_MIN_LENGTH - 5)),
            ("numeric_only", "1" * django_settings.PASSWORD_MIN_LENGTH),
            ("common", "password1234"),
            ("too_similar", "ahmed_clinic99"),
            ("same_as_temp", self.temp_password),
        )
        for label, bad_pw in bad_candidates:
            with self.subTest(case=label):
                resp = client.post(
                    self.change_url,
                    {
                        "current_password": self.temp_password,
                        "new_password": bad_pw,
                    },
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf_token,
                )
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                body = resp.json()
                self.assertEqual(body["code"], "validation_error")
                self.assertIsInstance(body["errors"]["new_password"], list)
                self.assertGreater(len(body["errors"]["new_password"]), 0)

        user.refresh_from_db()
        self.assertTrue(user.must_change_password)

    def test_patient_and_super_admin_never_gated_and_endpoint_returns_403(self) -> None:
        for role_code, uname, email in (
            (RoleCode.PATIENT, "patient_flag", "patient.flag@retara.local"),
            (RoleCode.SUPER_ADMIN, "admin_flag", "admin.flag@retara.local"),
        ):
            with self.subTest(role=role_code):
                self._create_user(uname, email, role_code, must_change_password=True)
                client, csrf_token, login_data = self._login_csrf(
                    uname, self.temp_password
                )
                self.assertFalse(login_data["user"]["must_change_password"])
                self.assertFalse(client.get(self.me_url).json()["user"]["must_change_password"])
                self.assertEqual(
                    client.get(reverse("doctor-list")).status_code,
                    status.HTTP_200_OK,
                )

                resp = client.post(
                    self.change_url,
                    {
                        "current_password": self.temp_password,
                        "new_password": self.new_password,
                    },
                    format="json",
                    HTTP_X_CSRFTOKEN=csrf_token,
                )
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(resp.json()["code"], "password_change_not_required")

    def test_unauthenticated_returns_401_and_csrf_is_enforced(self) -> None:
        anon = APIClient(enforce_csrf_checks=True)
        self.assertEqual(anon.get(self.csrf_url).status_code, status.HTTP_204_NO_CONTENT)
        token = anon.cookies["csrftoken"].value
        unauth_resp = anon.post(
            self.change_url,
            {
                "current_password": self.temp_password,
                "new_password": self.new_password,
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(unauth_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(unauth_resp.json()["code"], "not_authenticated")

        self._create_user(
            "csrf_pharm",
            "csrf.pharm@retara.local",
            RoleCode.PHARMACY_USER,
            must_change_password=True,
        )
        authed_client, _, _ = self._login_csrf("csrf_pharm", self.temp_password)
        no_csrf_resp = authed_client.post(
            self.change_url,
            {
                "current_password": self.temp_password,
                "new_password": self.new_password,
            },
            format="json",
        )
        self.assertEqual(no_csrf_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_change_password_throttle_returns_429(self) -> None:
        self._create_user(
            "throttle_pharm",
            "throttle.pharm@retara.local",
            RoleCode.PHARMACY_USER,
            must_change_password=True,
        )
        client, csrf_token, _ = self._login_csrf("throttle_pharm", self.temp_password)
        throttled = None
        for idx in range(12):
            resp = client.post(
                self.change_url,
                {
                    "current_password": f"wrong-{idx}",
                    "new_password": self.new_password,
                },
                format="json",
                HTTP_X_CSRFTOKEN=csrf_token,
            )
            if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                throttled = resp
                break

        self.assertIsNotNone(throttled)
        assert throttled is not None
        self.assertEqual(throttled.json()["code"], "too_many_requests")

    def test_password_policy_endpoint_returns_settings_min_length(self) -> None:
        from django.conf import settings as django_settings

        policy_url = reverse("auth-password-policy")
        anon_resp = self.client.get(policy_url)
        self.assertEqual(anon_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            anon_resp.json(),
            {"min_length": django_settings.PASSWORD_MIN_LENGTH},
        )

        self._create_user(
            "policy_doc",
            "policy.doc@retara.local",
            RoleCode.DOCTOR,
            must_change_password=True,
        )
        client, _, _ = self._login_csrf("policy_doc", self.temp_password)
        pending_resp = client.get(policy_url)
        self.assertEqual(pending_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            pending_resp.json(),
            {"min_length": django_settings.PASSWORD_MIN_LENGTH},
        )


class PatientScreeningIntegrationTests(APITestCase):
    def setUp(self) -> None:
        self.password = "Str0ng-Passw0rd!"
        self.patient = User.objects.create_user(
            username="screening_patient",
            email="screening.patient@retara.local",
            password=self.password,
            full_name="Ayesha Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.consent = ConsentRecord.objects.create(
            user=self.patient,
            terms_accepted=True,
            privacy_accepted=True,
        )
        # CON-01 gate: analysis requires recorded consent (S2-13).
        ImageAnalysisConsent.objects.create(
            user=self.patient,
            version=ANALYSIS_CONSENT_VERSION,
        )
        self.doctor = User.objects.create_user(
            username="screening_doctor",
            email="screening.doctor@retara.local",
            password=self.password,
            full_name="Dr. Tariq",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.validate_url = reverse("patient-screening-validate")
        self.summary_url = reverse("patient-screening-summary")

    def _login_csrf(self, username: str) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get(reverse("auth-csrf"))
        self.assertEqual(csrf_resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf = client.cookies["csrftoken"].value
        login_resp = client.post(
            reverse("auth-login"),
            {"identifier": username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        return client, client.cookies["csrftoken"].value

    def test_requires_authenticated_patient_and_csrf(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        anon_resp = self.client.get(self.summary_url)
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        doc_client, doc_csrf = self._login_csrf(self.doctor.username)
        doc_summary = doc_client.get(self.summary_url)
        self.assertEqual(doc_summary.status_code, status.HTTP_403_FORBIDDEN)

        img = SimpleUploadedFile("eye.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        doc_upload = doc_client.post(
            self.validate_url,
            {"file": img},
            format="multipart",
            HTTP_X_CSRFTOKEN=doc_csrf,
        )
        self.assertEqual(doc_upload.status_code, status.HTTP_403_FORBIDDEN)

        pat_client, _ = self._login_csrf(self.patient.username)
        no_csrf = pat_client.post(
            self.validate_url,
            {"file": SimpleUploadedFile("eye.png", b"123", content_type="image/png")},
            format="multipart",
        )
        self.assertEqual(no_csrf.status_code, status.HTTP_403_FORBIDDEN)

    def test_upload_blocked_without_analysis_consent(self) -> None:
        """CON-01 / S2-13: analysis is blocked until consent is recorded."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        ImageAnalysisConsent.objects.filter(user=self.patient).delete()
        pat_client, csrf = self._login_csrf(self.patient.username)
        resp = pat_client.post(
            self.validate_url,
            {"file": SimpleUploadedFile("eye.png", b"123", content_type="image/png")},
            format="multipart",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "consent_required")

        # Recording consent unblocks the same upload.
        ImageAnalysisConsent.objects.create(
            user=self.patient, version=ANALYSIS_CONSENT_VERSION
        )
        with patch(
            "accounts.ai_client.forward_image_validation"
        ) as mock_forward:
            mock_forward.return_value = type(
                "R", (), {"status_code": 200, "payload": {"scan_id": 1}}
            )()
            ok = pat_client.post(
                self.validate_url,
                {"file": SimpleUploadedFile("eye.png", b"123", content_type="image/png")},
                format="multipart",
                HTTP_X_CSRFTOKEN=csrf,
            )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)

    def test_patient_upload_forwards_to_ai_service_and_audits(self) -> None:
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .ai_client import AIServiceResponse

        pat_client, csrf = self._login_csrf(self.patient.username)

        mocked_payload = {
            "status": "success",
            "scan_id": 42,
            "modality": "fundus",
            "accepted": True,
            "eye_score": 0.9994,
            "threshold": 0.9892419,
            "probabilities": {
                "fundus": 0.9993,
                "front_eye": 0.0001,
                "face_or_selfie": 0.0,
                "non_eye": 0.0006,
                "other_medical": 0.0,
            },
            "quality_check": "pending_separate_validator",
            "screening_eligible": False,
            "reject_reason": None,
            "routing": {
                "request_id": "req-123",
                "modality": "fundus",
                "selected_destination": "model_a",
                "routing_status": "model_unavailable",
                "model_configured": False,
                "reason": "Model A (Fundus Disease Screening) is not configured yet.",
                "created_at": None,
            },
            "message": "Fundus modality accepted. Image quality validation is pending.",
        }

        with patch(
            "accounts.ai_client.forward_image_validation",
            return_value=AIServiceResponse(status_code=200, payload=mocked_payload),
        ) as mock_forward:
            img = SimpleUploadedFile("fundus.png", b"fake-png-bytes", content_type="image/png")
            resp = pat_client.post(
                self.validate_url,
                {"file": img, "eye_side": "left", "source": "upload"},
                format="multipart",
                HTTP_X_CSRFTOKEN=csrf,
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["modality"], "fundus")
        self.assertEqual(resp.json()["routing"]["selected_destination"], "model_a")
        mock_forward.assert_called_once()
        call_kwargs = mock_forward.call_args.kwargs
        self.assertEqual(call_kwargs["user_id"], self.patient.id)
        self.assertEqual(call_kwargs["consent_record_id"], self.consent.id)
        self.assertEqual(call_kwargs["eye_side"], "left")

        audit = AuditLog.objects.filter(
            actor_user=self.patient,
            action="screening_image_validated",
        ).first()
        self.assertIsNotNone(audit)
        assert audit is not None
        self.assertEqual(audit.entity_id, 42)
        self.assertEqual(audit.changes["modality"], "fundus")

    def test_ai_service_unavailable_returns_503(self) -> None:
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .ai_client import AIServiceUnavailableError

        pat_client, csrf = self._login_csrf(self.patient.username)
        with patch(
            "accounts.ai_client.forward_image_validation",
            side_effect=AIServiceUnavailableError("down"),
        ):
            img = SimpleUploadedFile("fundus.png", b"fake-png-bytes", content_type="image/png")
            resp = pat_client.post(
                self.validate_url,
                {"file": img},
                format="multipart",
                HTTP_X_CSRFTOKEN=csrf,
            )
        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(resp.json()["code"], "ai_service_unavailable")

    def test_summary_endpoint_returns_safe_structure(self) -> None:
        pat_client, _ = self._login_csrf(self.patient.username)
        resp = pat_client.get(self.summary_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertIn("total_scans", data)
        self.assertIn("accepted_scans", data)
        self.assertIn("rejected_scans", data)
        self.assertIn("recent_scans", data)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ResendVerificationEmailTests(APITestCase):
    csrf_url = reverse("auth-csrf")
    resend_url = reverse("auth-verify-email-resend")
    verify_url = reverse("auth-verify-email")

    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()

    def _csrf_client(self) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        resp = client.get(self.csrf_url)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        return client, resp.cookies["csrftoken"].value

    def _create_patient(
        self,
        username: str,
        email: str,
        *,
        verified: bool = False,
    ) -> User:
        return User.objects.create_user(
            username=username,
            email=email,
            password="Strong-Password-123!",
            role_code=RoleCode.PATIENT,
            is_active=True,
            is_email_verified=verified,
        )

    def test_requires_valid_csrf_token(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        missing_resp = client.post(
            self.resend_url,
            {"email": "patient@retara.local"},
            format="json",
        )
        self.assertEqual(missing_resp.status_code, status.HTTP_403_FORBIDDEN)

        csrf_client, _ = self._csrf_client()
        invalid_resp = csrf_client.post(
            self.resend_url,
            {"email": "patient@retara.local"},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(invalid_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_rejects_missing_empty_whitespace_and_malformed_email(self) -> None:
        client, token = self._csrf_client()
        for payload in (
            {},
            {"email": ""},
            {"email": "   "},
            {"email": "not-an-email"},
        ):
            with self.subTest(payload=payload):
                resp = client.post(
                    self.resend_url,
                    payload,
                    format="json",
                    HTTP_X_CSRFTOKEN=token,
                )
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(resp.json()["code"], "validation_error")

    def test_unverified_user_rotates_token_invalidates_old_preserves_used_and_verifies_new(
        self,
    ) -> None:
        user = self._create_patient("resend_user", "resend@retara.local", verified=False)
        old_token = EmailToken.issue(user, purpose=EmailToken.Purpose.VERIFY)
        used_token = EmailToken.issue(user, purpose=EmailToken.Purpose.VERIFY)
        used_token.used_at = timezone.now()
        used_token.save(update_fields=["used_at"])

        client, csrf_token = self._csrf_client()
        resp = client.post(
            self.resend_url,
            {"email": "  RESEND@Retara.Local  "},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["code"], "verification_sent")

        # Old unused verify token must be deleted (not marked used_at).
        self.assertFalse(EmailToken.objects.filter(pk=old_token.pk).exists())
        # Pre-existing already-used token must remain untouched.
        self.assertTrue(EmailToken.objects.filter(pk=used_token.pk).exists())

        unused_tokens = EmailToken.objects.filter(
            user=user,
            purpose=EmailToken.Purpose.VERIFY,
            used_at__isnull=True,
        )
        self.assertEqual(unused_tokens.count(), 1)
        new_token = unused_tokens.get()
        self.assertNotEqual(new_token.token, old_token.token)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["resend@retara.local"])
        self.assertIn(f"/verify-email?token={new_token.token}", mail.outbox[0].body)

        # Old link returns invalid_token (never token_used).
        old_resp = self.client.get(f"{self.verify_url}?token={old_token.token}")
        self.assertEqual(old_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(old_resp.json()["code"], "invalid_token")

        # New link verifies the account successfully.
        new_resp = self.client.get(f"{self.verify_url}?token={new_token.token}")
        self.assertEqual(new_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(new_resp.json()["code"], "email_verified")
        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)

    def test_multiple_consecutive_resends_keep_only_latest_token_valid(self) -> None:
        user = self._create_patient("multi_user", "multi@retara.local", verified=False)
        client, csrf_token = self._csrf_client()
        issued_tokens: list[str] = []

        for _ in range(3):
            resp = client.post(
                self.resend_url,
                {"email": "multi@retara.local"},
                format="json",
                HTTP_X_CSRFTOKEN=csrf_token,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            unused = EmailToken.objects.filter(
                user=user,
                purpose=EmailToken.Purpose.VERIFY,
                used_at__isnull=True,
            )
            self.assertEqual(unused.count(), 1)
            issued_tokens.append(unused.get().token)

        self.assertEqual(len(set(issued_tokens)), 3)
        self.assertEqual(len(mail.outbox), 3)

        # Earlier tokens must be rejected as invalid_token.
        for superseded in issued_tokens[:-1]:
            resp = self.client.get(f"{self.verify_url}?token={superseded}")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(resp.json()["code"], "invalid_token")

        # Only the latest token succeeds.
        latest_resp = self.client.get(f"{self.verify_url}?token={issued_tokens[-1]}")
        self.assertEqual(latest_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(latest_resp.json()["code"], "email_verified")
        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)

    def test_unknown_and_verified_emails_return_neutral_200_without_sending_mail(
        self,
    ) -> None:
        verified_user = self._create_patient(
            "verified_patient", "verified@retara.local", verified=True
        )
        client, csrf_token = self._csrf_client()

        unknown_resp = client.post(
            self.resend_url,
            {"email": "missing@retara.local"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        verified_resp = client.post(
            self.resend_url,
            {"email": "verified@retara.local"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(unknown_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(verified_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(unknown_resp.json(), verified_resp.json())
        self.assertEqual(unknown_resp.json()["code"], "verification_sent")
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(EmailToken.objects.filter(user=verified_user).exists())

    def test_email_delivery_failure_rolls_back_and_returns_503(self) -> None:
        user = self._create_patient(
            "rollback_user", "rollback@retara.local", verified=False
        )
        old_token = EmailToken.issue(user, purpose=EmailToken.Purpose.VERIFY)
        client, csrf_token = self._csrf_client()

        with patch(
            "accounts.views.send_mail", side_effect=RuntimeError("SMTP down")
        ):
            resp = client.post(
                self.resend_url,
                {"email": "rollback@retara.local"},
                format="json",
                HTTP_X_CSRFTOKEN=csrf_token,
            )

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(resp.json()["code"], "email_delivery_failed")
        self.assertTrue(EmailToken.objects.filter(pk=old_token.pk).exists())
        self.assertEqual(
            EmailToken.objects.filter(
                user=user, purpose=EmailToken.Purpose.VERIFY
            ).count(),
            1,
        )

    def test_rate_limit_returns_429_with_retry_after_guidance(self) -> None:
        client, csrf_token = self._csrf_client()
        for idx in range(5):
            ok_resp = client.post(
                self.resend_url,
                {"email": f"limit_{idx}@retara.local"},
                format="json",
                HTTP_X_CSRFTOKEN=csrf_token,
            )
            self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)

        throttled = client.post(
            self.resend_url,
            {"email": "limit_5@retara.local"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        body = throttled.json()
        self.assertEqual(body["code"], "too_many_requests")
        self.assertIn("Retry-After", throttled)
        self.assertIn("retry_after", body)
        self.assertGreater(int(throttled["Retry-After"]), 0)
        self.assertGreater(int(body["retry_after"]), 0)


class PatientAnalysisConsentTests(APITestCase):
    """CON-01 / S2-12: consent record model and API (date and version)."""

    def setUp(self) -> None:
        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.patient = User.objects.create_user(
            username="consent_patient",
            email="consent.patient@retara.local",
            password=self.password,
            full_name="Sana Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.doctor = User.objects.create_user(
            username="consent_doctor",
            email="consent.doctor@retara.local",
            password=self.password,
            full_name="Dr. Faraz",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.url = reverse("patient-analysis-consent")

    def _login_csrf(self, username: str) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get(reverse("auth-csrf"))
        self.assertEqual(csrf_resp.status_code, status.HTTP_204_NO_CONTENT)
        csrf = client.cookies["csrftoken"].value
        login_resp = client.post(
            reverse("auth-login"),
            {"identifier": username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        return client, client.cookies["csrftoken"].value

    def test_requires_authenticated_patient(self) -> None:
        anon = self.client.get(self.url)
        self.assertEqual(anon.status_code, status.HTTP_401_UNAUTHORIZED)

        doc_client, _ = self._login_csrf(self.doctor.username)
        self.assertEqual(
            doc_client.get(self.url).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            doc_client.post(self.url, {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_get_reports_not_granted_before_consent(self) -> None:
        client, _ = self._login_csrf(self.patient.username)
        resp = client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()["consent"]
        self.assertFalse(body["granted"])
        self.assertEqual(body["current_version"], ANALYSIS_CONSENT_VERSION)
        self.assertIsNone(body["granted_at"])

    def test_post_records_consent_with_date_and_version(self) -> None:
        client, csrf = self._login_csrf(self.patient.username)
        resp = client.post(
            self.url,
            {"acknowledged": True},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        body = resp.json()["consent"]
        self.assertTrue(body["granted"])
        self.assertEqual(body["version"], ANALYSIS_CONSENT_VERSION)
        self.assertIsNotNone(body["granted_at"])

        consent = ImageAnalysisConsent.objects.get(user=self.patient)
        self.assertEqual(consent.version, ANALYSIS_CONSENT_VERSION)
        self.assertIsNotNone(consent.granted_at)

        # Subsequent GET reflects the stored record.
        after = client.get(self.url).json()["consent"]
        self.assertTrue(after["granted"])
        self.assertEqual(after["granted_at"], body["granted_at"])

    def test_post_is_idempotent_and_writes_audit_log(self) -> None:
        client, csrf = self._login_csrf(self.patient.username)
        first = client.post(
            self.url, {"acknowledged": True}, format="json", HTTP_X_CSRFTOKEN=csrf
        )
        second = client.post(
            self.url, {"acknowledged": True}, format="json", HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(
            ImageAnalysisConsent.objects.filter(user=self.patient).count(), 1
        )
        self.assertTrue(
            AuditLog.objects.filter(
                actor_user=self.patient, action="analysis_consent_granted"
            ).exists()
        )

    def test_csrf_required_for_post(self) -> None:
        client, _ = self._login_csrf(self.patient.username)
        resp = client.post(self.url, {"acknowledged": True}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_version_bump_requires_reconsent(self) -> None:
        client, csrf = self._login_csrf(self.patient.username)
        client.post(
            self.url, {"acknowledged": True}, format="json", HTTP_X_CSRFTOKEN=csrf
        )

        # Simulate a consent-text version bump: old record no longer satisfies
        # the gate, a new row is created for the new version.
        ImageAnalysisConsent.objects.filter(user=self.patient).update(version="0.9")
        stale = client.get(self.url).json()["consent"]
        self.assertFalse(stale["granted"])

        resp = client.post(
            self.url, {"acknowledged": True}, format="json", HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            ImageAnalysisConsent.objects.filter(user=self.patient).count(), 2
        )


class PatientScanImageAccessTests(APITestCase):
    """RET-98 / IMG-06 (S2-15, S2-16): secure private storage access control.

    eye_scan is owned by ai-services (Alembic); tests create a minimal SQLite
    copy of the table so the Django read path can be exercised end to end.
    """

    PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"fake-image-payload"

    def setUp(self) -> None:
        import tempfile

        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.owner = User.objects.create_user(
            username="scan_owner",
            email="scan.owner@retara.local",
            password=self.password,
            full_name="Owner Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.other_patient = User.objects.create_user(
            username="scan_stranger",
            email="scan.stranger@retara.local",
            password=self.password,
            full_name="Other Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.doctor = User.objects.create_user(
            username="scan_doctor",
            email="scan.doctor@retara.local",
            password=self.password,
            full_name="Dr. Viewer",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )

        # Private storage folder per test (the agreed ai-services layout).
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        storage_override = override_settings(EYE_SCAN_STORAGE_DIR=self._tmp.name)
        storage_override.enable()
        self.addCleanup(storage_override.disable)

        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS eye_scan (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    storage_key TEXT NOT NULL
                )
                """
            )
            cursor.execute("DELETE FROM eye_scan")

        self._write_image("scans/owner-scan.png", self.PNG_BYTES)
        self._insert_scan(1, self.owner.id, "scans/owner-scan.png")

        self.url = reverse("patient-scan-image", args=[1])

    def _write_image(self, rel_path: str, data: bytes) -> None:
        from pathlib import Path

        target = Path(self._tmp.name) / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def _insert_scan(self, scan_id: int, user_id: int, storage_key: str) -> None:
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO eye_scan (id, user_id, storage_key) VALUES (%s, %s, %s)",
                [scan_id, user_id, storage_key],
            )

    def _login(self, username: str) -> APIClient:
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get(reverse("auth-csrf")).cookies["csrftoken"].value
        resp = client.post(
            reverse("auth-login"),
            {"identifier": username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return client

    def test_anonymous_gets_401(self) -> None:
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_owner_can_fetch_own_image(self) -> None:
        client = self._login(self.owner.username)
        resp = client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp["Content-Type"], "image/png")
        self.assertEqual(resp["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(resp.streaming_content), self.PNG_BYTES)

    def test_other_patient_is_forbidden(self) -> None:
        client = self._login(self.other_patient.username)
        resp = client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "forbidden")

    def test_authorized_doctor_can_fetch(self) -> None:
        client = self._login(self.doctor.username)
        resp = client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(resp.streaming_content), self.PNG_BYTES)

    def test_missing_scan_is_404(self) -> None:
        client = self._login(self.owner.username)
        resp = client.get(reverse("patient-scan-image", args=[999]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp.json()["code"], "scan_not_found")

    def test_path_traversal_outside_storage_is_blocked(self) -> None:
        from pathlib import Path

        # Secret file one level ABOVE the storage dir; a traversal key must
        # never resolve to it.
        secret = Path(self._tmp.name) / "secret.png"
        secret.write_bytes(b"SECRET-BYTES")
        self._insert_scan(2, self.owner.id, "../secret.png")

        client = self._login(self.owner.username)
        resp = client.get(reverse("patient-scan-image", args=[2]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp.json()["code"], "scan_not_found")

    def test_missing_file_on_disk_is_404(self) -> None:
        self._insert_scan(3, self.owner.id, "scans/deleted.png")
        client = self._login(self.owner.username)
        resp = client.get(reverse("patient-scan-image", args=[3]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_production_settings_enforce_https_transfer(self) -> None:
        """IMG-06 AC: transfer uses HTTPS — pin production security settings."""
        import os
        import subprocess
        import sys

        code = (
            "import config.settings as s;"
            "print('|'.join(["
            "str(int(bool(s.SESSION_COOKIE_SECURE))),"
            "str(int(bool(s.CSRF_COOKIE_SECURE))),"
            "str(s.SECURE_HSTS_SECONDS),"
            "str(s.SECURE_PROXY_SSL_HEADER),"
            "str(int(bool(s.SECURE_CONTENT_TYPE_NOSNIFF))),"
            "]))"
        )
        env = dict(os.environ, DJANGO_DEBUG="false")
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        session_secure, csrf_secure, hsts, proxy, nosniff = proc.stdout.strip().split(
            "|"
        )
        self.assertEqual(session_secure, "1")
        self.assertEqual(csrf_secure, "1")
        self.assertEqual(int(hsts), 31536000)
        self.assertIn("HTTP_X_FORWARDED_PROTO", proxy)
        self.assertIn("'https'", proxy)
        self.assertEqual(nosniff, "1")


class PatientScreeningUploadTests(APITestCase):
    """IMG-01 / IMG-02 (S2-17, S2-19, S2-20, S2-22): fundus & front-eye upload."""

    JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"fake-jpeg-payload"
    PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"fake-png-payload"

    def setUp(self) -> None:
        import tempfile

        cache.clear()
        self.password = "Str0ng-Passw0rd!"
        self.patient = User.objects.create_user(
            username="upload_patient",
            email="upload.patient@retara.local",
            password=self.password,
            full_name="Upload Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.doctor = User.objects.create_user(
            username="upload_doctor",
            email="upload.doctor@retara.local",
            password=self.password,
            full_name="Dr. Upload",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )
        self.consent = ImageAnalysisConsent.objects.create(
            user=self.patient, version=ANALYSIS_CONSENT_VERSION
        )

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        storage_override = override_settings(EYE_SCAN_STORAGE_DIR=self._tmp.name)
        storage_override.enable()
        self.addCleanup(storage_override.disable)

        self.url = reverse("patient-screening-upload")

    def _login_csrf(self, username: str) -> tuple[APIClient, str]:
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get(reverse("auth-csrf")).cookies["csrftoken"].value
        resp = client.post(
            reverse("auth-login"),
            {"identifier": username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return client, client.cookies["csrftoken"].value

    def _upload(
        self,
        client: APIClient,
        csrf: str,
        data: dict,
        files: dict | None = None,
    ):
        from django.core.files.uploadedfile import SimpleUploadedFile

        payload = dict(data)
        if files is None:
            files = {
                "file": SimpleUploadedFile(
                    "scan.jpg", self.JPEG_BYTES, content_type="image/jpeg"
                )
            }
        payload.update(files)
        return client.post(self.url, payload, format="multipart", HTTP_X_CSRFTOKEN=csrf)

    def test_requires_authenticated_patient(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        anon = self.client.post(
            self.url,
            {"file": SimpleUploadedFile("s.jpg", self.JPEG_BYTES, "image/jpeg")},
            format="multipart",
        )
        self.assertEqual(anon.status_code, status.HTTP_401_UNAUTHORIZED)

        doc_client, doc_csrf = self._login_csrf(self.doctor.username)
        resp = self._upload(doc_client, doc_csrf, {})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_csrf_required(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get(reverse("auth-csrf")).cookies["csrftoken"].value
        client.post(
            reverse("auth-login"),
            {"identifier": self.patient.username, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        resp = client.post(
            self.url,
            {"file": SimpleUploadedFile("s.jpg", self.JPEG_BYTES, "image/jpeg")},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_fundus_jpeg_accepted_and_stored(self) -> None:
        """S2-17 AC: JPEG up to the size limit is accepted and stored privately."""
        import hashlib
        from pathlib import Path

        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(client, csrf, {})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        body = resp.json()["upload"]
        self.assertEqual(body["image_type"], "fundus")  # default
        self.assertEqual(body["mime_type"], "image/jpeg")
        self.assertEqual(body["file_size_bytes"], len(self.JPEG_BYTES))
        self.assertIsNotNone(body["uploaded_at"])

        record = ScreeningUpload.objects.get(user=self.patient)
        self.assertEqual(record.sha256, hashlib.sha256(self.JPEG_BYTES).hexdigest())
        self.assertEqual(record.consent, self.consent)

        stored = Path(self._tmp.name) / record.storage_key
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.read_bytes(), self.JPEG_BYTES)
        # Never stored outside the agreed folder.
        self.assertTrue(
            stored.resolve().is_relative_to(Path(self._tmp.name).resolve())
        )

        self.assertTrue(
            AuditLog.objects.filter(
                actor_user=self.patient, action="screening_image_uploaded"
            ).exists()
        )

    def test_png_accepted(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(
            client,
            csrf,
            {},
            files={
                "file": SimpleUploadedFile(
                    "scan.png", self.PNG_BYTES, content_type="image/png"
                )
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.json()["upload"]["mime_type"], "image/png")

    def test_non_jpeg_png_content_type_rejected(self) -> None:
        """S2-19: only JPEG/PNG are accepted."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(
            client,
            csrf,
            {},
            files={
                "file": SimpleUploadedFile(
                    "scan.gif", b"GIF89a-not-an-eye", content_type="image/gif"
                )
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "unsupported_image_type")
        self.assertEqual(ScreeningUpload.objects.count(), 0)

    def test_magic_bytes_must_match_declared_type(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(
            client,
            csrf,
            {},
            files={
                "file": SimpleUploadedFile(
                    "scan.png", self.JPEG_BYTES, content_type="image/png"
                )
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "unsupported_image_type")

    def test_file_over_size_limit_rejected(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        client, csrf = self._login_csrf(self.patient.username)
        big = b"\xff\xd8\xff\xe0" + b"0" * (10 * 1024 * 1024)
        resp = self._upload(
            client,
            csrf,
            {},
            files={
                "file": SimpleUploadedFile("big.jpg", big, content_type="image/jpeg")
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        self.assertEqual(resp.json()["code"], "file_too_large")
        self.assertEqual(ScreeningUpload.objects.count(), 0)

    def test_missing_file_rejected(self) -> None:
        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(client, csrf, {}, files={})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "validation_error")

    def test_empty_file_rejected(self) -> None:
        from django.core.files.uploadedfile import SimpleUploadedFile

        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(
            client,
            csrf,
            {},
            files={
                "file": SimpleUploadedFile("e.jpg", b"", content_type="image/jpeg")
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "empty_file")

    def test_upload_blocked_without_analysis_consent(self) -> None:
        """CON-01 gate applies to the upload API too (S2-12 dependency)."""
        ImageAnalysisConsent.objects.filter(user=self.patient).delete()
        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(client, csrf, {})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "consent_required")
        self.assertEqual(ScreeningUpload.objects.count(), 0)

    def test_invalid_image_type_rejected(self) -> None:
        """S2-20: only known image types are recorded."""
        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(client, csrf, {"image_type": "mri"})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "invalid_image_type")
        self.assertEqual(ScreeningUpload.objects.count(), 0)

    def test_front_eye_image_type_recorded(self) -> None:
        """S2-20 / S2-22: front-eye upload records image_type=front_eye."""
        client, csrf = self._login_csrf(self.patient.username)
        resp = self._upload(client, csrf, {"image_type": "front_eye"})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        body = resp.json()["upload"]
        self.assertEqual(body["image_type"], "front_eye")
        record = ScreeningUpload.objects.get(user=self.patient)
        self.assertEqual(record.image_type, "front_eye")

        # The stored image is readable through the access-controlled image
        # endpoint (RET-98 / IMG-06) by its owner.
        view_resp = client.get(reverse("patient-scan-image", args=[record.id]))
        self.assertEqual(view_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(view_resp.streaming_content), self.JPEG_BYTES)
        view_resp.close()

    def test_uploaded_image_not_reachable_by_other_patient(self) -> None:
        client, csrf = self._login_csrf(self.patient.username)
        record_id = self._upload(client, csrf, {}).json()["upload"]["id"]

        other_client, _ = self._login_csrf(self.doctor.username)
        # Doctor is authorized (RET-98 AC).
        doctor_resp = other_client.get(
            reverse("patient-scan-image", args=[record_id])
        )
        self.assertEqual(doctor_resp.status_code, status.HTTP_200_OK)
        b"".join(doctor_resp.streaming_content)
        doctor_resp.close()

        stranger = User.objects.create_user(
            username="upload_stranger",
            email="upload.stranger@retara.local",
            password=self.password,
            full_name="Stranger",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        stranger_client, _ = self._login_csrf(stranger.username)
        stranger_resp = stranger_client.get(
            reverse("patient-scan-image", args=[record_id])
        )
        self.assertEqual(stranger_resp.status_code, status.HTTP_403_FORBIDDEN)
