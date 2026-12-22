# RET-140 / S2-35 - Implement resend-verification API
- Date: 2026-12-21
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feat/RET-140-resend-verification-api` / PR not opened yet

## What I changed
- Added `auth_resend_verification: "5/hour"` throttle rate in `backend/config/settings.py` under `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`.
- Updated `retara_exception_handler` in `backend/accounts/exceptions.py` so `Throttled` (`429 too_many_requests`) responses include `Retry-After` HTTP header and `retry_after` (integer seconds, rounded up) in the JSON body when `exc.wait` is available.
- Added `ResendVerificationEmailSerializer` in `backend/accounts/serializers.py` to validate and normalize (`strip().lower()`) email addresses.
- Added `RESEND_VERIFICATION_MESSAGE` and `ResendVerificationEmailView` in `backend/accounts/views.py`:
  - Uses `EnforceCsrfOnlyAuthentication`, `AllowAny`, `ScopedRateThrottle` (`throttle_scope = "auth_resend_verification"`).
  - Returns identical neutral `200 OK` (`code: "verification_sent"`) for unknown, already-verified, and unverified emails to prevent account enumeration.
  - For existing unverified users, inside `transaction.atomic()`, **deletes** all previous unused `EmailToken(purpose="verify", used_at__isnull=True)` rows (avoiding `used_at` so old links return `invalid_token` rather than `token_used`), issues a fresh 24-hour `secrets.token_urlsafe(32)` token, and calls `send_mail(..., fail_silently=False)`.
  - On email delivery failure, raises `_EmailDeliveryError` to roll back the DB transaction (preserving the previous token and discarding the new one) and returns `503 email_delivery_failed`.
- Registered `POST /api/auth/verify-email/resend/` (`name="auth-verify-email-resend"`) in `backend/accounts/urls.py`.
- Added focused `ResendVerificationEmailTests` (6 tests) in `backend/accounts/tests.py` covering CSRF enforcement, invalid email validation, token rotation + old link rejection (`invalid_token`) + new link verification (`email_verified`), neutral `200` for unknown/already-verified emails, DB rollback on email failure (`503 email_delivery_failed`), and rate limiting (`429 too_many_requests` with `Retry-After` header and `retry_after` field).

## Files touched
- `backend/config/settings.py`
- `backend/accounts/exceptions.py`
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `docs/ai/worklog/2026-12-21-umar-RET-140-resend-verification-api.md` (new)

## How to run and verify
- `backend\.venv\Scripts\python.exe backend\manage.py check`: `System check identified no issues (0 silenced).`
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: `No changes detected` (no schema/migration changes required).
- `docker compose up -d db`: started `retara-db` (`postgres:16`, healthy on `5432`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.ResendVerificationEmailTests accounts.tests.RegistrationApiTests --verbosity=2`: all 6 `ResendVerificationEmailTests` and all 10 `RegistrationApiTests` passed (`ok`).

## Decisions and assumptions
- Matched `auth_password_reset` rate (`5/hour`) for `auth_resend_verification`.
- Deleted unused `EmailToken(purpose="verify", used_at__isnull=True)` rows rather than setting `used_at`, per the `RET-150` / `VerifyEmailStatus.tsx` caveat where `token_used` is rendered as already verified.
- Left `frontend/` untouched (belongs to `RET-141`).

## Problems met and how they were fixed
- PostgreSQL container was stopped at first; started `retara-db` via `docker compose up -d db` before running tests.
- In `backend/accounts/tests.py`, `unittest.mock.patch` is imported directly as `patch` (changed `mock.patch` to `patch`).
- `LoginApiTests` class name passed in the test command did not exist (`AttributeError`), while all 16 tests in `ResendVerificationEmailTests` and `RegistrationApiTests` passed cleanly.

## Open issues / next steps
- Implement the frontend `"Resend verification email"` UI in `RET-141`.
- Expand comprehensive edge-case tests in `RET-142`.
