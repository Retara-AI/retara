from datetime import date, timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from .models import Patient, RoleCode, User


class PatientProfileTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            "sample", "sample@example.test", full_name="Sam Example", is_email_verified=True
        )
        cls.url = reverse("patient-me-profile")

    def setUp(self):
        self.client.force_login(self.user)

    def test_initial_read_does_not_create_row(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"patient": {
            "full_name": "Sam Example", "date_of_birth": None, "age": None,
            "gender": "", "phone": "", "city": "",
            "diabetes": None, "hypertension": None,
            "allergies": "", "medications": "", "health_notes": "",
        }})
        self.assertFalse(Patient.objects.exists())

    def test_create_edit_and_clear(self):
        payload = {
            "full_name": "  Pat Example ", "date_of_birth": "2000-01-01",
            "gender": "undisclosed", "phone": " +1 202-555-0147 ", "city": " Lahore ",
        }
        response = self.client.patch(self.url, payload, format="json")
        self.assertEqual(response.status_code, 200)
        expected = {key: value.strip() for key, value in payload.items()}
        expected["age"] = timezone.localdate().year - 2000
        expected.update({
            "diabetes": None,
            "hypertension": None,
            "allergies": "",
            "medications": "",
            "health_notes": "",
        })
        self.assertEqual(response.json(), {"patient": expected})
        self.assertEqual(self.client.get(self.url).json(), response.json())
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, expected["full_name"])
        pk = Patient.objects.get().pk
        changes = {"phone": "", "date_of_birth": None, "gender": "other"}
        response = self.client.put(self.url, changes, format="json")
        self.assertEqual(response.json(), {"patient": {**expected, **changes, "age": None}})
        self.assertEqual(Patient.objects.get().pk, pk)
        self.assertEqual(self.client.get(self.url).json(), response.json())

    def test_age_changes_on_birthday(self):
        profile = Patient(date_of_birth=date(2002, 7, 5))
        with patch("accounts.models.timezone.localdate", return_value=date(2026, 7, 4)):
            self.assertEqual(profile.age, 23)
        with patch("accounts.models.timezone.localdate", return_value=date(2026, 7, 5)):
            self.assertEqual(profile.age, 24)

    def test_invalid_input_never_writes(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        for field, value in [
            ("full_name", "  "), ("full_name", "a" * 151), ("full_name", 123),
            ("gender", "invalid"), ("date_of_birth", str(tomorrow)),
            ("date_of_birth", "2001-02-29"), ("phone", "call me"),
            ("phone", "+123"), ("phone", "1" * 31), ("city", "x" * 81), ("city", []),
        ]:
            with self.subTest(field=field, value=value):
                payload = {"full_name": "Changed", field: value}
                response = self.client.patch(self.url, payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "validation_error")
                self.assertIn(field, response.json()["fields"])
        self.assertEqual(self.client.patch(self.url, {}, format="json").status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Sam Example")
        self.assertFalse(Patient.objects.exists())

    def test_owner_is_session_user_and_account_fields_are_protected(self):
        other = User.objects.create_user("other", "other@example.test")
        profile = Patient.objects.create(user=other, city="Other City")
        url = f"{self.url}?user_id={other.pk}"
        self.assertEqual(self.client.get(url).json()["patient"]["city"], "")
        self.assertEqual(self.client.patch(url, {"city": "My City"}, format="json").status_code, 200)
        profile.refresh_from_db()
        self.assertEqual(profile.city, "Other City")
        for key in (
            "user", "user_id", "id", "patient_id", "role", "role_id", "password",
            "is_active", "is_email_verified", "must_change_password", "is_superuser",
            "groups", "user_permissions", "email", "username", "age", "unknown",
        ):
            with self.subTest(key=key):
                response = self.client.patch(self.url, {"city": "Changed", key: other.pk}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(key, response.json()["fields"])
        self.assertEqual(Patient.objects.get(user=self.user).city, "My City")

    def test_anonymous_and_other_roles_denied(self):
        self.client.logout()
        for role in [None, RoleCode.DOCTOR, RoleCode.CLINIC_ADMIN,
                     RoleCode.PHARMACY_USER, RoleCode.SUPER_ADMIN]:
            if role:
                user = User.objects.create_user(role, f"{role}@example.test", role_code=role)
                self.client.force_login(user)
            for method in ("get", "patch", "put"):
                with self.subTest(role=role, method=method):
                    response = getattr(self.client, method)(self.url, {"city": "Test"})
                    self.assertEqual(response.status_code, 403 if role else 401)
                    self.assertEqual(response.json()["code"], "forbidden" if role else "not_authenticated")
        self.assertFalse(Patient.objects.exists())

    def test_csrf_required_for_writes(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        client.get(reverse("auth-csrf"))
        for method in (client.patch, client.put):
            self.assertEqual(method(self.url, {"city": "Test"}, format="json").status_code, 403)
            response = method(self.url, {"city": "Test"}, format="json",
                              HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
            self.assertEqual(response.status_code, 200)

    def test_unique_link_and_role(self):
        Patient.objects.create(user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Patient.objects.create(user=self.user)
        doctor = User.objects.create_user("doc", "doc@example.test", role_code=RoleCode.DOCTOR)
        with self.assertRaises(ValidationError):
            Patient.objects.create(user=doctor)

    def test_profile_failure_rolls_back_name(self):
        with patch.object(Patient, "save", side_effect=IntegrityError), self.assertRaises(IntegrityError):
            self.client.patch(self.url, {"full_name": "Changed"}, format="json")
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Sam Example")

    def test_legacy_first_save_and_name_only_edit_use_account_name(self):
        User.objects.filter(pk=self.user.pk).update(full_name="")
        self.assertEqual(self.client.get(self.url).json()["patient"]["full_name"], "")
        first = self.client.patch(self.url, {"city": "London"}, format="json")
        self.assertEqual(first.status_code, 200)
        profile = Patient.objects.get(user=self.user)
        self.assertEqual(profile.city, "London")

        edited = self.client.patch(self.url, {"full_name": " Pat Example "}, format="json")
        expected = {**first.json()["patient"], "full_name": "Pat Example"}
        self.assertEqual(edited.json(), {"patient": expected})
        self.assertEqual(self.client.get(self.url).json(), edited.json())
        account = self.client.get(reverse("auth-me")).json()["user"]
        self.assertEqual(account["full_name"], "Pat Example")
        self.assertEqual(account["username"], self.user.username)
        self.assertEqual(Patient.objects.get(user=self.user).pk, profile.pk)

    def test_patch_preserves_omitted_fields_and_clears_optional_text(self):
        profile = Patient.objects.create(
            user=self.user, date_of_birth=date(2000, 2, 29), gender="female",
            phone="+44 20 7946 0123", city="London",
        )
        before = self.client.get(self.url).json()["patient"]
        response = self.client.patch(self.url, {"city": " York "}, format="json")
        self.assertEqual(response.json()["patient"], {**before, "city": "York"})
        self.assertEqual(self.client.get(self.url).json(), response.json())
        response = self.client.patch(self.url, {"city": "", "gender": ""}, format="json")
        self.assertEqual(response.json()["patient"], {**before, "city": "", "gender": ""})
        profile.refresh_from_db()
        self.assertEqual((profile.city, profile.gender), ("", ""))
        self.assertEqual(profile.phone, before["phone"])
        self.assertEqual(profile.date_of_birth, date(2000, 2, 29))

    def test_birth_today_and_leap_day_age_on_later_reads(self):
        today = timezone.localdate().isoformat()
        response = self.client.patch(self.url, {"date_of_birth": today}, format="json")
        self.assertEqual(response.json()["patient"]["age"], 0)
        response = self.client.patch(self.url, {"date_of_birth": "2000-02-29"}, format="json")
        self.assertEqual(response.status_code, 200)
        for day, age in [(date(2024, 2, 28), 23), (date(2024, 2, 29), 24),
                         (date(2024, 3, 1), 24)]:
            with self.subTest(day=day), patch("accounts.models.timezone.localdate", return_value=day):
                self.assertEqual(self.client.get(self.url).json()["patient"]["age"], age)

    def test_birth_date_requires_yyyy_mm_dd(self):
        for value in ("2000-1-1", "2000-1-01", "2000-01-1", "20000101", "2000-W02-1"):
            with self.subTest(value=value):
                response = self.client.patch(self.url, {"date_of_birth": value}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("date_of_birth", response.json()["fields"])
        self.assertFalse(Patient.objects.exists())

    def test_maximum_lengths_and_international_phone_boundaries(self):
        limits = {"full_name": "A" * 150, "city": "B" * 80, "gender": "male",
                  "phone": "+" + "-".join("123456789012345")}
        response = self.client.patch(self.url, limits, format="json")
        self.assertEqual(response.status_code, 200)
        saved = self.client.get(self.url).json()["patient"]
        for key, value in limits.items():
            self.assertEqual(saved[key], value)
        for phone in ("1234567", "+44 (20) 7946-0123"):
            with self.subTest(phone=phone):
                response = self.client.patch(self.url, {"phone": phone}, format="json")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(Patient.objects.get(user=self.user).phone, phone)

    def test_invalid_edits_preserve_existing_profile_and_account(self):
        Patient.objects.create(user=self.user, city="York", phone="1234567", gender="female")
        before = self.client.get(self.url).json()
        for field, value in [
            ("phone", "123456"), ("phone", "+" + "1" * 16), ("phone", "1234567-"),
            ("phone", "123+4567"), ("phone", "+" + " 1" * 15), ("phone", 1234567),
            ("date_of_birth", "31/12/2000"), ("date_of_birth", ""), ("date_of_birth", False),
            ("gender", "Female"), ("gender", None), ("phone", None), ("city", None),
            ("full_name", None),
        ]:
            with self.subTest(field=field, value=value):
                payload = {"full_name": "New Name", "city": "London", field: value}
                response = self.client.patch(self.url, payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()["fields"])
                self.assertEqual(self.client.get(self.url).json(), before)

    def test_malformed_json_non_object_and_unsupported_methods(self):
        malformed = self.client.patch(self.url, '{"city":', content_type="application/json")
        self.assertEqual(malformed.status_code, 400)
        self.assertIn("detail", malformed.json())
        response = self.client.patch(self.url, [{"city": "York"}], format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.json()["fields"])
        for method in (self.client.post, self.client.delete):
            response = method(self.url, {"city": "York"}, format="json")
            self.assertEqual(response.status_code, 405)
            self.assertIn("detail", response.json())
        self.assertFalse(Patient.objects.exists())

    def test_pending_password_change_precedes_role_denial(self):
        doctor = User.objects.create_user(
            "pending", "pending@example.test", role_code=RoleCode.DOCTOR, must_change_password=True
        )
        self.client.force_login(doctor)
        response = self.client.patch(self.url, {"city": "York"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "password_change_required")
        self.assertFalse(Patient.objects.exists())

    def test_failure_after_both_updates_rolls_back_existing_records(self):
        profile = Patient.objects.create(user=self.user, city="York")
        original_save = Patient.save

        def fail_after_save(instance, *args, **kwargs):
            original_save(instance, *args, **kwargs)
            self.assertEqual(Patient.objects.get(pk=profile.pk).city, "London")
            self.assertEqual(User.objects.get(pk=self.user.pk).full_name, "New Name")
            raise IntegrityError("Simulated update failure")

        with patch.object(Patient, "save", fail_after_save), self.assertRaisesRegex(
            IntegrityError, "Simulated update failure"
        ):
            self.client.patch(self.url, {"city": "London", "full_name": "New Name"}, format="json")
        profile.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(profile.city, "York")
        self.assertEqual(self.user.full_name, "Sam Example")


class PatientHealthInfoTests(APITestCase):
    me_url = reverse("patient-me-profile")

    @staticmethod
    def _doctor_health_url(patient_id: int) -> str:
        return reverse("doctor-patient-health-info", kwargs={"patient_id": patient_id})

    def setUp(self) -> None:
        self.patient_user = User.objects.create_user(
            "health_pat",
            "health.pat@retara.local",
            full_name="Ayesha Health",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.other_patient_user = User.objects.create_user(
            "other_health_pat",
            "other.health.pat@retara.local",
            full_name="Other Patient",
            role_code=RoleCode.PATIENT,
            is_email_verified=True,
        )
        self.doctor_user = User.objects.create_user(
            "health_doc",
            "health.doc@retara.local",
            full_name="Dr. Health",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
        )

    def test_patient_saves_and_clears_optional_health_information(self) -> None:
        self.client.force_login(self.patient_user)

        save_resp = self.client.patch(
            self.me_url,
            {
                "diabetes": True,
                "hypertension": False,
                "allergies": "  Penicillin, dust  ",
                "medications": "  Metformin 500mg  ",
                "health_notes": "  Annual retina checkup  ",
            },
            format="json",
        )
        self.assertEqual(save_resp.status_code, 200)
        patient_data = save_resp.json()["patient"]
        self.assertIs(patient_data["diabetes"], True)
        self.assertIs(patient_data["hypertension"], False)
        self.assertEqual(patient_data["allergies"], "Penicillin, dust")
        self.assertEqual(patient_data["medications"], "Metformin 500mg")
        self.assertEqual(patient_data["health_notes"], "Annual retina checkup")

        clear_resp = self.client.patch(
            self.me_url,
            {
                "diabetes": None,
                "hypertension": None,
                "allergies": "",
                "medications": "",
                "health_notes": "",
            },
            format="json",
        )
        self.assertEqual(clear_resp.status_code, 200)
        cleared = clear_resp.json()["patient"]
        self.assertIsNone(cleared["diabetes"])
        self.assertIsNone(cleared["hypertension"])
        self.assertEqual(cleared["allergies"], "")
        self.assertEqual(cleared["medications"], "")
        self.assertEqual(cleared["health_notes"], "")

    def test_health_information_rejects_invalid_types_and_oversized_text(self) -> None:
        self.client.force_login(self.patient_user)
        for field, bad_value in (
            ("diabetes", "yes"),
            ("hypertension", 1),
            ("allergies", "a" * 1001),
            ("medications", "b" * 1001),
            ("health_notes", "c" * 2001),
        ):
            with self.subTest(field=field, bad_value=bad_value):
                resp = self.client.patch(
                    self.me_url,
                    {field: bad_value},
                    format="json",
                )
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json()["code"], "validation_error")
                self.assertIn(field, resp.json()["fields"])

    def test_authorized_doctor_can_read_patient_health_info(self) -> None:
        patient = Patient.objects.create(
            user=self.patient_user,
            gender="female",
            diabetes=True,
            hypertension=False,
            allergies="Sulfa drugs",
            medications="Insulin",
            health_notes="Monitor macular edema",
        )
        self.client.force_login(self.doctor_user)

        resp = self.client.get(self._doctor_health_url(patient.id))
        self.assertEqual(resp.status_code, 200)
        info = resp.json()["health_info"]
        self.assertEqual(info["patient_id"], patient.id)
        self.assertEqual(info["full_name"], "Ayesha Health")
        self.assertIs(info["diabetes"], True)
        self.assertIs(info["hypertension"], False)
        self.assertEqual(info["allergies"], "Sulfa drugs")
        self.assertEqual(info["medications"], "Insulin")
        self.assertEqual(info["health_notes"], "Monitor macular edema")

    def test_doctor_health_info_access_control_and_not_found(self) -> None:
        patient = Patient.objects.create(
            user=self.patient_user,
            diabetes=True,
            allergies="Peanuts",
        )
        url = self._doctor_health_url(patient.id)

        # Anonymous -> 401
        self.client.logout()
        anon_resp = self.client.get(url)
        self.assertEqual(anon_resp.status_code, 401)
        self.assertEqual(anon_resp.json()["code"], "not_authenticated")

        # Patient (even owner) and non-doctor roles -> 403 forbidden
        for role_code, uname in (
            (None, None),
            (RoleCode.CLINIC_ADMIN, "health_ca"),
            (RoleCode.PHARMACY_USER, "health_pharm"),
            (RoleCode.SUPER_ADMIN, "health_sa"),
        ):
            actor = (
                self.other_patient_user
                if role_code is None
                else User.objects.create_user(
                    uname,
                    f"{uname}@retara.local",
                    role_code=role_code,
                    is_email_verified=True,
                )
            )
            with self.subTest(actor=actor.username):
                self.client.force_login(actor)
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.json()["code"], "forbidden")

        # Pending first-login password change on doctor -> 403 password_change_required
        pending_doc = User.objects.create_user(
            "health_pending_doc",
            "health.pending.doc@retara.local",
            role_code=RoleCode.DOCTOR,
            is_email_verified=True,
            must_change_password=True,
        )
        self.client.force_login(pending_doc)
        pending_resp = self.client.get(url)
        self.assertEqual(pending_resp.status_code, 403)
        self.assertEqual(pending_resp.json()["code"], "password_change_required")

        # Missing or inactive patient -> 404 patient_not_found
        self.client.force_login(self.doctor_user)
        missing_resp = self.client.get(self._doctor_health_url(999999))
        self.assertEqual(missing_resp.status_code, 404)
        self.assertEqual(missing_resp.json()["code"], "patient_not_found")

        self.patient_user.is_active = False
        self.patient_user.save(update_fields=["is_active", "updated_at"])
        inactive_resp = self.client.get(url)
        self.assertEqual(inactive_resp.status_code, 404)
        self.assertEqual(inactive_resp.json()["code"], "patient_not_found")
