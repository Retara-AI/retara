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

from .models import SEEDED_ROLES, ConsentRecord, EmailToken, Role, RoleCode, User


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
