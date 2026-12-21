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
