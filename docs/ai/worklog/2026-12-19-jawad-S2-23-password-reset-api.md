# S2-23 - Implement and verify password reset request and confirmation API
- Date: 2026-12-19
- Member: Jawad Ahmad
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/jawad-S2-23-password-reset-api` / PR not opened yet (Parent story: `AUTH-03` / `RET-99`)

## What I changed
- **Existing functionality verified (not duplicated)**:
  - `EmailToken` (`purpose = "password_reset"`), `PASSWORD_RESET_TOKEN_TTL = timedelta(hours=1)`, and `EMAIL_VERIFICATION_TOKEN_TTL = timedelta(hours=24)` in `backend/accounts/models.py`.
  - `PasswordResetRequestSerializer` (case-insensitive email trimming/lowercasing) and `PasswordResetConfirmSerializer` (`check_password_strength` backed by `settings.PASSWORD_MIN_LENGTH = 12`) in `backend/accounts/serializers.py`.
  - `POST /api/auth/password-reset/` and `POST /api/auth/password-reset/confirm/` routes in `backend/accounts/urls.py`, CSRF enforcement (`EnforceCsrfOnlyAuthentication`), `AllowAny` permissions, `5/hour` IP throttle (`auth_password_reset`), identical public `200` response body for registered and unregistered emails, and 1-hour expiry wording in API/email messages.
- **AUTH-11 compatibility fix (`PasswordResetConfirmView` in `backend/accounts/views.py`)**:
  - Updated `PasswordResetConfirmView` to set `must_change_password = False` (and include `"must_change_password"` in `update_fields`) alongside clearing `failed_login_attempts` and `locked_until` when a password reset succeeds.
  - Failed confirmation attempts leave `password`, `must_change_password`, `failed_login_attempts`, and `locked_until` untouched.
  - Role, `is_email_verified`, and `is_active` are never modified.
  - Forced first-login password change behavior (`User.requires_password_change`, `PasswordChangeCompleted`, `POST /api/auth/change-password/`) remains intact.
- **PostgreSQL concurrency and deadlock protection (`backend/accounts/views.py`)**:
  - `PasswordResetRequestView`: looks up `user_id` case-insensitively, then inside `transaction.atomic()` locks the `User` row with `select_for_update(of=("self",))`, deletes previous unused `password_reset` tokens, and issues the single new token with `PASSWORD_RESET_TOKEN_TTL` (1 hour). `send_mail(...)` runs after the atomic block commits so row locks are not held across mail I/O.
  - `PasswordResetConfirmView`: resolves the reset token's `pk` and `user_id`, then inside `transaction.atomic()` locks `User` FIRST (`select_for_update(of=("self",))`) and `EmailToken` SECOND (`select_for_update()`), matching `PasswordResetRequestView`, `LoginView`, and `ChangePasswordView` lock order to avoid deadlocks. Re-checks token existence, `used_at`, and expiry strictly on the locked row before consuming the token and updating the user atomically.
- **Automated and concurrency tests (`backend/accounts/tests.py`)**:
  - Extended `PasswordResetTests` with tests for case-insensitive email matching, 1-hour reset TTL, untouched 24-hour registration verification TTL, single remaining unused reset token in DB, rejection of email verification tokens on reset confirm, `must_change_password` cleared for `clinic_admin`/`doctor`/`pharmacy_user` (with initial gate confirmed before reset and workspace `200` after reset), failed reset preserving password/flag/lockout, all five roles preserving `role`/`is_email_verified`/`is_active`, CSRF enforcement on both endpoints, and `5/hour` throttling (`429 too_many_requests`) on both endpoints.
  - Added `PasswordResetConcurrencyTests(APITransactionTestCase)` using real PostgreSQL connections and `threading.Barrier(2)` to test concurrent confirmation of a single token (one `200 password_reset`, one `400 token_used`), concurrent reset requests (both `200`, exactly one surviving usable token, superseded token rejected with `400 invalid_token`), and concurrent request + confirm (no deadlock/500, consistent final DB state).
- **Documentation (`docs/api/auth.md`)**:
  - Updated Sections 7 and 8 to document case-insensitive matching, per-user locking and concurrency behavior, atomic confirmation, clearing `must_change_password` (AUTH-11) and lockout fields, untouched `role`/`is_email_verified`/`is_active` fields, and the team leader's 1-hour expiry instruction consistent with `D-014` (retaining 24-hour registration verification expiry).

## Files touched
- `backend/accounts/views.py`
- `backend/accounts/tests.py`
- `docs/api/auth.md`
- `docs/ai/worklog/2026-12-19-jawad-S2-23-password-reset-api.md` (new)

## How to run and verify
- Docker Compose & PostgreSQL:
  - `docker compose ps` -> `retara-db` (`postgres:16`) Up and healthy on `0.0.0.0:5432->5432/tcp`.
  - `backend\.venv\Scripts\python.exe backend\manage.py showmigrations accounts` -> `0001_initial` through `0008_availabilityslot` all `[X]` applied.
- Django checks:
  - `backend\.venv\Scripts\python.exe backend\manage.py check` -> `System check identified no issues (0 silenced).`
  - `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run` -> `No changes detected` (against PostgreSQL).
- Automated tests on PostgreSQL (`test_retara`):
  - `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.PasswordResetTests accounts.tests.PasswordResetConcurrencyTests accounts.tests.ForcedPasswordChangeTests accounts.tests.RegistrationApiTests accounts.tests.AuthApiTests accounts.tests.RoleAccessTests accounts.tests.CsrfTrustedOriginTests --verbosity=2`
  - Result: `Ran 52 tests in 121.249s` — `OK` (`System check identified no issues (0 silenced).`).
  - Covered: 15 tests in `PasswordResetTests`, 3 tests in `PasswordResetConcurrencyTests`, 8 tests in `ForcedPasswordChangeTests`, 10 tests in `RegistrationApiTests`, 10 tests in `AuthApiTests`, 3 tests in `RoleAccessTests`, 3 tests in `CsrfTrustedOriginTests`.
- Completed manual testing:
  - Password reset request for the registered development patient account succeeded.
  - Reset email was generated in the Django console.
  - Password reset succeeded.
  - Login with the new password succeeded.
  - Patient workspace was accessible.
  - AUTH-11 compatibility was verified through the 52 automated PostgreSQL tests; dedicated Doctor browser testing is deferred to S2-25.

## Decisions and assumptions
- Retained the 1-hour password reset token expiry (`PASSWORD_RESET_TOKEN_TTL = timedelta(hours=1)`) per team leader instruction consistent with `D-014`, overriding the 24-hour value in the original Jira description. Kept the 24-hour registration verification expiry (`EMAIL_VERIFICATION_TOKEN_TTL = timedelta(hours=24)`) unchanged.
- No new models or migrations were introduced; reused existing `EmailToken`, `User`, and serializer infrastructure.
- Sent reset emails immediately after releasing the `User` row lock in `PasswordResetRequestView` so SMTP/network I/O does not hold a PostgreSQL row lock.

## Problems met and how they were fixed
- `backend/.venv` was not present in this fresh local workspace (gitignored); created `backend/.venv` and installed `backend/requirements.txt` (`Django 5.2.20`, `djangorestframework 3.18.3`, `psycopg[binary] 3.3.10`, `python-dotenv 1.2.4`, `django-cors-headers 4.9.0`).
- Direct TCP connections to PostgreSQL (`127.0.0.1:5432`) and Docker CLI were blocked inside the Windows sandbox (`10013 Permission denied`), so Docker inspection, `showmigrations`, PostgreSQL `makemigrations --check --dry-run`, and the PostgreSQL test run were executed outside the sandbox while `manage.py check` ran sandboxed.

## Open issues / next steps
- No remaining code blockers for S2-23.
- Dedicated Doctor browser testing for AUTH-11 compatibility after email-link password reset is deferred to S2-25.
- Unrelated team follow-up: frontend dependency audit warning noted during local testing (outside S2-23 scope; not modified on this branch).
- Awaiting user review before committing, pushing, or opening a PR for `feature/jawad-S2-23-password-reset-api`.
- Optional follow-up (outside S2-23): audit whether `SuperAdminAccountCreateView` / `ClinicDoctorCreateView` mail-dispatch failure handling is needed for password reset in production SMTP deployments (currently `send_mail(..., fail_silently=False)` runs after token commit).
