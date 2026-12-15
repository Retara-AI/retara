# S1-17 - Implement Clinic Administrator doctor-account creation API
- Date: 2026-12-15
- Member: Jawad Ahmad
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/jawad-S1-17-doctor-account-api` / #37 (PR not opened yet)

## What I changed
- Extracted `_DoctorOptionalProfileSerializer` and `_normalize_fee_field` in `backend/accounts/serializers.py` so `DoctorProfileUpdateSerializer` and the new `ClinicDoctorCreateSerializer` share validation for `specialty`, `city`, `consultation_fee` / `fee`, `license_number`, `experience_years`, and `bio`.
- Added `ClinicDoctorCreateSerializer` in `backend/accounts/serializers.py`:
  - Requires `email`, `username`, and `full_name` (`allow_blank=False`, trimmed), plus optional doctor profile fields.
  - Normalizes `email` (`strip().lower()`), `username` (`strip()`, validated via `User.username_validator`), and `full_name` (`strip()`).
  - Rejects case-insensitive duplicate emails (`400 email_taken`) and duplicate usernames (`400 username_taken`).
- Added `_parse_clinic_id`, `_reject_mismatched_clinic_override`, and `ClinicDoctorCreateView` (`POST /api/clinic/doctors/`) in `backend/accounts/views.py` and wired `clinic-doctor-create` in `backend/accounts/urls.py`:
  - Guarded by `IsAuthenticated, IsClinicAdmin` with Django session + CSRF enforcement (`401 not_authenticated`, `403 forbidden`).
  - Derives clinic ownership strictly on the server from `Clinic.objects.filter(admin_user=request.user).first()`. Returns `400 clinic_not_found` if no clinic is linked, `403 forbidden` if the clinic is inactive, and `403 forbidden` if the request supplies a mismatched, fractional, boolean, or malformed `clinic_id` / `clinic` (preventing implicit integer truncation).
  - Unconditionally assigns `RoleCode.DOCTOR` regardless of any client-supplied `role` field.
  - Runs inside `transaction.atomic()`: generates a 16-character random temporary password satisfying `check_password_strength()`, creates `User` (`created_by=request.user`, `is_active=True`, `is_email_verified=True`, `must_change_password=True`), creates the linked `Doctor` (`clinic=clinic`, `full_name=user.full_name`, `is_active=True`), records an immutable `AuditLog` (`action="account_created"`, `entity_type="user"`, `entity_id=user.id`, `ip_address`, non-sensitive `changes` without passwords), and dispatches initial credentials via `django.core.mail.send_mail(..., fail_silently=False)`.
  - Rolls back `User`, `Doctor`, and `AuditLog` if email dispatch fails (`503 email_delivery_failed`) and never returns or logs plaintext temporary passwords.
  - Returns `201 Created` with `code="account_created"`, `user` (`serialize_user`), and `doctor` (`serialize_doctor_profile`).
- Added `ClinicDoctorCreateTests` (9 test methods) in `backend/accounts/tests.py`.
- Documented `POST /api/clinic/doctors/` in `docs/api/clinic.md` and linked it from `docs/api/auth.md`.

## Files touched
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `docs/api/clinic.md` (new)
- `docs/api/auth.md`
- `docs/ai/worklog/2026-12-15-jawad-S1-17-doctor-account-api.md` (new)

## How to run and verify
Against Docker Compose PostgreSQL 16 (`retara-db`, `localhost:5432`, matching `docker-compose.yml` and `backend/config/settings.py`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.ClinicDoctorCreateTests --verbosity=2`: passed (`Ran 9 tests in 86.910s — OK`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`Ran 77 tests in 357.889s — OK`).

### Verified Manual API Testing Results
- Clinic Administrator login (`POST /api/auth/login/` with CSRF) succeeded.
- Doctor account creation (`POST /api/clinic/doctors/`) succeeded (`201 Created`), assigning the `Doctor` (`doctor`) role and associating the `Doctor` profile with the authenticated administrator's clinic.
- Temporary credential email was generated through the local console email backend (`django.core.mail.backends.console.EmailBackend`; real SMTP delivery was not tested).
- Newly created doctor successfully logged in (`POST /api/auth/login/`) using the temporary password, and `must_change_password` returned `true` (the separate `AUTH-11` password-change endpoint was not tested here).
- Duplicate email registration attempt was rejected with `email_taken` (`400 Bad Request`).

### Manual Testing Instructions
1. Ensure Docker PostgreSQL is running (`docker compose up -d db`), migrations are applied (`backend\.venv\Scripts\python.exe backend\manage.py migrate`), and dev users are seeded (`backend\.venv\Scripts\python.exe backend\manage.py seed_dev_users`).
2. Start the Django backend (`backend\.venv\Scripts\python.exe backend\manage.py runserver`).
3. Fetch a CSRF cookie (`GET http://localhost:8000/api/auth/csrf/`) and sign in as `dev_clinic` (`POST http://localhost:8000/api/auth/login/` with `{"identifier": "dev_clinic", "password": "dev-only-pass-123"}` and `X-CSRFToken`).
4. Send `POST http://localhost:8000/api/clinic/doctors/` with the session cookie, updated `X-CSRFToken` cookie value, and JSON body `{"email": "new.doctor@retara.local", "username": "dr_new_test", "full_name": "Dr. New Test", "specialty": "General Ophthalmology"}`.
5. Confirm `201 Created` returns `user.role == "doctor"`, `user.must_change_password == true`, `doctor.clinic_id` matching `dev_clinic`'s clinic, and no plaintext password in the JSON response; read the generated temporary password from the Django console email output.
6. Verify the new doctor can sign in at `POST http://localhost:8000/api/auth/login/` with the emailed credentials and receives `user.must_change_password == true`.

## Decisions and assumptions
- Followed Flow B in `docs/sprint1/diagrams/D-03-account-creation-sequence.md` by placing the endpoint at `POST /api/clinic/doctors/`.
- Required `email`, `username`, and `full_name`, while keeping `specialty`, `city`, `consultation_fee`/`fee`, `license_number`, `experience_years`, and `bio` optional so minimal payloads succeed and richer onboarding payloads persist directly on `Doctor`.
- Rejected mismatched client-supplied `clinic_id` / `clinic` values with `403 forbidden` while still deriving the target `Clinic` exclusively from `request.user`.
- Kept `docker-compose.yml` (`5432:5432`) and `backend/config/settings.py` (`POSTGRES_PORT` default `"5432"`) unchanged: verification showed `retara-db` runs on `localhost:5432`, while port `5433` on the local host belonged to a separate PostgreSQL service that rejected the project's `retara` credentials.

## Problems met and how they were fixed
- Connecting to `localhost:5433` raised `FATAL: password authentication failed for user "retara"` because the Docker Compose `retara-db` container was running on port `5432` per `docker-compose.yml` and `.env.example`. Verified `retara-db` health on `5432` and ran the full Django check and test suite against `retara-db`.

## Open issues / next steps
- S1-18 (Clinic Administrator doctor management UI) and `AUTH-11` (`/change-password` backend endpoint if not yet implemented on `main`) remain outside S1-17 scope.
