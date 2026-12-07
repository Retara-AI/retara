from datetime import timedelta
from io import StringIO

from django.apps import apps
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import SEEDED_ROLES, Clinic, DoctorProfile, Role, RoleCode, User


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


class SeedClinicsDoctorsCommandTests(APITestCase):
    @override_settings(DEBUG=True)
    def test_seed_creates_clinics_and_doctors_idempotently(self) -> None:
        call_command("seed_dev_users", stdout=StringIO())
        call_command("seed_dev_clinics_doctors", stdout=StringIO())

        self.assertEqual(Clinic.objects.count(), 6)
        self.assertEqual(DoctorProfile.objects.count(), 12)
        # 12 seeded doctors plus dev_doctor created by seed_dev_users.
        self.assertEqual(
            User.objects.filter(role__code=RoleCode.DOCTOR).count(),
            13,
        )

        lead_clinic = Clinic.objects.get(name="Lahore Eye Care Centre")
        self.assertEqual(lead_clinic.city, "Lahore")
        self.assertEqual(lead_clinic.admin.username, "dev_clinic")

        # Second run stays idempotent.
        call_command("seed_dev_clinics_doctors", stdout=StringIO())
        self.assertEqual(Clinic.objects.count(), 6)
        self.assertEqual(DoctorProfile.objects.count(), 12)

    @override_settings(DEBUG=False)
    def test_seed_refuses_when_debug_false(self) -> None:
        with self.assertRaises(CommandError):
            call_command("seed_dev_clinics_doctors")


class DirectorySearchTests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "dev-only-pass-123"
        self.patient = User.objects.create_user(
            username="search_patient",
            email="search_patient@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
        )
        self.client.force_login(self.patient)

        self.lahore_clinic = Clinic.objects.create(name="Alpha Eye Clinic", city="Lahore")
        self.karachi_clinic = Clinic.objects.create(
            name="Beta Eye Clinic", city="Karachi"
        )
        self.closed_clinic = Clinic.objects.create(
            name="Closed Eye Clinic",
            city="Lahore",
            is_active=False,
        )

        self.ayesha = self._make_doctor(
            "dr_search_ayesha",
            "Ayesha",
            "Khan",
            "Retina Specialist",
            self.lahore_clinic,
        )
        self.bilal = self._make_doctor(
            "dr_search_bilal",
            "Bilal",
            "Ahmed",
            "Glaucoma Specialist",
            self.karachi_clinic,
        )
        self.inactive_user_doctor = self._make_doctor(
            "dr_search_inactive",
            "Inactive",
            "Doctor",
            "Ophthalmology",
            self.lahore_clinic,
        )
        User.objects.filter(pk=self.inactive_user_doctor.user_id).update(
            is_active=False
        )
        self.inactive_clinic_doctor = self._make_doctor(
            "dr_search_closed",
            "Closed",
            "Clinic Doctor",
            "Ophthalmology",
            self.closed_clinic,
        )

        self.doctor_search_url = reverse("doctor-search")
        self.clinic_search_url = reverse("clinic-search")

    def _make_doctor(
        self,
        username: str,
        first_name: str,
        last_name: str,
        specialty: str,
        clinic: Clinic,
    ) -> DoctorProfile:
        user = User.objects.create_user(
            username=username,
            email=f"{username}@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
        )
        return DoctorProfile.objects.create(
            user=user,
            clinic=clinic,
            first_name=first_name,
            last_name=last_name,
            specialty=specialty,
        )

    def _names(self, response) -> list[str]:
        return [item["full_name"] for item in response.json()["results"]]

    def test_search_requires_authentication(self) -> None:
        self.client.logout()
        resp = self.client.get(self.doctor_search_url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(resp.json()["code"], "not_authenticated")

        clinic_resp = self.client.get(self.clinic_search_url)
        self.assertEqual(clinic_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_doctor_search_by_name(self) -> None:
        resp = self.client.get(self.doctor_search_url, {"q": "ayesha"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(self._names(resp), ["Ayesha Khan"])

        resp = self.client.get(self.doctor_search_url, {"q": "khan"})
        self.assertEqual(self._names(resp), ["Ayesha Khan"])

    def test_doctor_search_by_city_and_specialty(self) -> None:
        resp = self.client.get(self.doctor_search_url, {"city": "karachi"})
        self.assertEqual(self._names(resp), ["Bilal Ahmed"])

        resp = self.client.get(self.doctor_search_url, {"specialty": "glaucoma"})
        self.assertEqual(self._names(resp), ["Bilal Ahmed"])

        resp = self.client.get(
            self.doctor_search_url,
            {"city": "lahore", "specialty": "retina"},
        )
        self.assertEqual(self._names(resp), ["Ayesha Khan"])

    def test_doctor_search_returns_only_active_doctors(self) -> None:
        resp = self.client.get(self.doctor_search_url, {"q": "inactive"})
        self.assertEqual(resp.json()["count"], 0)

        resp = self.client.get(self.doctor_search_url, {"q": "closed"})
        self.assertEqual(resp.json()["count"], 0)

        resp = self.client.get(self.doctor_search_url)
        names = self._names(resp)
        self.assertNotIn("Inactive Doctor", names)
        self.assertNotIn("Closed Clinic Doctor", names)
        self.assertEqual(resp.json()["count"], 2)

    def test_clinic_search_by_name_city_and_active_only(self) -> None:
        resp = self.client.get(self.clinic_search_url, {"q": "alpha"})
        self.assertEqual(
            [item["name"] for item in resp.json()["results"]],
            ["Alpha Eye Clinic"],
        )

        resp = self.client.get(self.clinic_search_url, {"city": "karachi"})
        self.assertEqual(
            [item["name"] for item in resp.json()["results"]],
            ["Beta Eye Clinic"],
        )

        resp = self.client.get(self.clinic_search_url)
        names = [item["name"] for item in resp.json()["results"]]
        self.assertNotIn("Closed Eye Clinic", names)
        self.assertEqual(resp.json()["count"], 2)

    def test_doctor_search_is_paginated(self) -> None:
        for index in range(12):
            self._make_doctor(
                f"dr_page_{index:02d}",
                "Page",
                f"Doctor{index:02d}",
                "Ophthalmology",
                self.lahore_clinic,
            )

        page_one = self.client.get(self.doctor_search_url)
        self.assertEqual(page_one.json()["count"], 14)
        self.assertEqual(len(page_one.json()["results"]), 10)
        self.assertIsNotNone(page_one.json()["next"])
        self.assertIsNone(page_one.json()["previous"])

        page_two = self.client.get(self.doctor_search_url, {"page": 2})
        self.assertEqual(len(page_two.json()["results"]), 4)
        self.assertIsNone(page_two.json()["next"])
        self.assertIsNotNone(page_two.json()["previous"])


class ClinicDoctorManagementTests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "dev-only-pass-123"
        self.clinic_admin = User.objects.create_user(
            username="admin_alpha",
            email="admin_alpha@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
        )
        self.clinic_a = Clinic.objects.create(
            name="Alpha Eye Clinic",
            city="Lahore",
            admin=self.clinic_admin,
        )

        self.other_admin = User.objects.create_user(
            username="admin_beta",
            email="admin_beta@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
        )
        self.clinic_b = Clinic.objects.create(
            name="Beta Eye Clinic",
            city="Karachi",
            admin=self.other_admin,
        )

        self.clinic_less_admin = User.objects.create_user(
            username="admin_homeless",
            email="admin_homeless@retara.local",
            password=self.password,
            role_code=RoleCode.CLINIC_ADMIN,
        )
        self.patient = User.objects.create_user(
            username="clinic_patient",
            email="clinic_patient@retara.local",
            password=self.password,
            role_code=RoleCode.PATIENT,
        )

        self.url = reverse("clinic-doctors")
        self.client.force_login(self.clinic_admin)

    def _make_doctor(
        self,
        username: str,
        clinic: Clinic,
        active: bool = True,
        first_name: str = "Test",
        last_name: str = "Doctor",
        specialty: str = "Ophthalmology",
    ) -> DoctorProfile:
        user = User.objects.create_user(
            username=username,
            email=f"{username}@retara.local",
            password=self.password,
            role_code=RoleCode.DOCTOR,
            is_active=active,
        )
        return DoctorProfile.objects.create(
            user=user,
            clinic=clinic,
            first_name=first_name,
            last_name=last_name,
            specialty=specialty,
        )

    def test_non_clinic_admin_is_forbidden(self) -> None:
        self.client.force_login(self.patient)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "forbidden")

        post_resp = self.client.post(
            self.url,
            {"username": "x", "email": "x@retara.local"},
            format="json",
        )
        self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_clinic_admin_without_clinic_is_forbidden(self) -> None:
        self.client.force_login(self.clinic_less_admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()["code"], "no_clinic")

    def test_list_is_scoped_to_own_clinic_and_active_doctors(self) -> None:
        self._make_doctor("doc_a_one", self.clinic_a, first_name="Alpha", last_name="One")
        self._make_doctor(
            "doc_a_inactive",
            self.clinic_a,
            active=False,
            first_name="Alpha",
            last_name="Hidden",
        )
        self._make_doctor("doc_b_one", self.clinic_b, first_name="Beta", last_name="One")

        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        payload = resp.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["full_name"], "Alpha One")
        self.assertEqual(payload["results"][0]["clinic_name"], "Alpha Eye Clinic")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_create_doctor_account_with_credential_email(self) -> None:
        payload = {
            "username": "dr_new",
            "email": "dr_new@retara.local",
            "first_name": "Nadia",
            "last_name": "Sheraz",
            "specialty": "Cataract Surgery",
        }
        resp = self.client.post(self.url, payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("message", resp.json())
        self.assertEqual(resp.json()["doctor"]["full_name"], "Nadia Sheraz")
        self.assertEqual(resp.json()["doctor"]["clinic_name"], "Alpha Eye Clinic")

        doctor_user = User.objects.get(username="dr_new")
        self.assertEqual(doctor_user.role.code, RoleCode.DOCTOR)
        self.assertEqual(doctor_user.created_by, self.clinic_admin)
        self.assertTrue(doctor_user.must_change_password)
        self.assertFalse(doctor_user.is_email_verified)
        self.assertTrue(doctor_user.is_active)
        self.assertTrue(doctor_user.has_usable_password())
        self.assertTrue(doctor_user.password.startswith("pbkdf2_"))

        profile = doctor_user.doctor_profile
        self.assertEqual(profile.clinic, self.clinic_a)
        self.assertEqual(profile.specialty, "Cataract Surgery")

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["dr_new@retara.local"])
        self.assertIn("dr_new", mail.outbox[0].body)
        self.assertIn("Temporary password", mail.outbox[0].body)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_create_duplicate_username_or_email_rejected(self) -> None:
        self._make_doctor("doc_taken", self.clinic_a)

        duplicate_username = {
            "username": "doc_taken",
            "email": "fresh@retara.local",
            "first_name": "A",
            "last_name": "B",
            "specialty": "Ophthalmology",
        }
        resp = self.client.post(self.url, duplicate_username, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "validation_error")
        self.assertEqual(User.objects.filter(username="doc_taken").count(), 1)

        duplicate_email = {
            "username": "doc_fresh",
            "email": "DOC_TAKEN@retara.local",
            "first_name": "A",
            "last_name": "B",
            "specialty": "Ophthalmology",
        }
        resp = self.client.post(self.url, duplicate_email, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.filter(username="doc_fresh").count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_create_doctor_requires_all_fields(self) -> None:
        resp = self.client.post(self.url, {"username": "doc_missing"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()["code"], "validation_error")
        self.assertEqual(User.objects.filter(username="doc_missing").count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_unauthenticated_cannot_manage_doctors(self) -> None:
        self.client.logout()
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(resp.json()["code"], "not_authenticated")
