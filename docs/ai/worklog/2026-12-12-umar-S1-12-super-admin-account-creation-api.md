# RET-30 / S1-12 - Super Admin account-creation API (clinic, pharmacy) with credential email
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-30-super-admin-account-api` / not opened yet

## What I changed
- Added `SuperAdminAccountCreateSerializer` in `backend/accounts/serializers.py`:
  - Accepts required `email`, `username`, `role` and optional `full_name`, `name` (organization name, defaulting to `""`).
  - Normalizes `email` (`strip().lower()`), `username` (`strip()`, validated via `User.username_validator`), and `role` (`strip().lower()`).
  - Restricts `role` strictly to `clinic_admin` and `pharmacy_user` (`400 invalid_role` otherwise).
  - Rejects case-insensitive duplicate emails (`400 email_taken`) and duplicate usernames (`400 username_taken`).
- Added `SuperAdminAccountCreateView` (`POST /api/admin/accounts/`) in `backend/accounts/views.py` and wired it in `backend/accounts/urls.py` (`admin-account-create`):
  - Restricted to authenticated `super_admin` users (`IsAuthenticated`, `IsSuperAdmin`) with Django session + CSRF enforcement (`401 not_authenticated`, `403 forbidden`).
  - Runs inside `transaction.atomic()`: generates a 16-character random password satisfying `check_password_strength()`, creates `User` (`created_by=request.user`, `must_change_password=True`, `is_active=True`, `is_email_verified=True`), creates the linked `Clinic(admin_user=user, name=...)` or `Pharmacy(user=user, name=...)`, and emails initial credentials via `django.core.mail.send_mail` (`fail_silently=False`).
  - Rolls back `User` and `Clinic`/`Pharmacy` creation if email dispatch fails, returning `503 email_delivery_failed`.
  - Leaves audit-log persistence deferred to `RET-32 / S1-14`.
- Added `SuperAdminAccountCreateTests` (8 tests) in `backend/accounts/tests.py`.
- Documented `POST /api/admin/accounts/` in `docs/api/admin.md` and linked it from `docs/api/auth.md`.

## Files touched
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `docs/api/admin.md` (new)
- `docs/api/auth.md`
- `docs/ai/worklog/2026-12-12-umar-S1-12-super-admin-account-creation-api.md` (new)

## How to run and verify
Against PostgreSQL 16 (`retara-db` via `docker compose up -d db`, using `config.settings`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`Ran 60 tests in 159.179s — OK`, including all 8 tests in `SuperAdminAccountCreateTests`).

## Decisions and assumptions
- Placed the endpoint at `POST /api/admin/accounts/` under `accounts/urls.py` (no conflict with Django Admin at `/admin/`).
- Provisioned clinic and pharmacy users with `is_email_verified=True` (consistent with `seed_dev_users` and `ADM-01` credential-email onboarding; only self-registered `patient` accounts verify via `/api/auth/verify-email/`).
- Kept `full_name` and `name` optional (`default=""`) so payloads with only `{email, username, role}` succeed while still allowing optional organization/contact names (`S1-13` / `CLN-01` / `PHM-01`).
- Never returns the plaintext temporary password in the HTTP response; credentials are sent only via email.

## Problems met and how they were fixed
- Caught `_EmailDeliveryError` cleanly around `send_mail()` inside `transaction.atomic()` so SMTP/backend exceptions trigger full DB rollback before returning `503 email_delivery_failed`, without masking unrelated exceptions.

## Open issues / next steps
- Wire `AuditLog` creation in `SuperAdminAccountCreateView` under `RET-32 / S1-14`.
- Build the Super Admin account-creation UI in `RET-31 / S1-13` against `POST /api/admin/accounts/`.
