# RET-33 / S1-15 - Implement doctor profile API (specialty, city, fee, availability)
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-33-doctor-profile-api` / not opened yet

## What I changed
- Added `AvailabilitySlot` (`db_table = "availability_slot"`) to `backend/accounts/models.py` aligned with `docs/sprint1/diagrams/RetaraERD.pdf` (`doctor` FK `CASCADE`, `slot_start`, `slot_end`, `created_at`, `CheckConstraint` `availabilityslot_end_gt_start`, index `avail_doctor_start_idx`), and registered `AvailabilitySlotAdmin` in `backend/accounts/admin.py`.
- Generated additive migration `backend/accounts/migrations/0008_availabilityslot.py` depending on `accounts.0007_auditlog` (existing migrations `0001`–`0007` untouched).
- Added `AvailabilitySlotInputSerializer`, `DoctorProfileUpdateSerializer`, `serialize_doctor_profile`, and `serialize_public_doctor` in `backend/accounts/serializers.py`:
  - Validates `full_name`, `specialty`, `city`, `consultation_fee` / `fee` (`>= 0`), `license_number`, `experience_years` (`0..80`), `bio`, and `availability` (list of `{slot_start, slot_end}` with `slot_end > slot_start` and no overlapping windows).
- Added `DoctorMeProfileView` (`GET` / `PATCH` / `PUT /api/doctors/me/profile/`) and `DoctorListView` (`GET /api/doctors/`) in `backend/accounts/views.py` and wired routes in `backend/accounts/urls.py`:
  - `GET`/`PATCH`/`PUT /api/doctors/me/profile/` restricted to `IsAuthenticated, IsDoctor` (`401` anonymous, `403` non-doctor); resolves `Doctor` profile (auto-creating from `created_by`'s `Clinic` if absent), syncs `full_name` atomically with `User.full_name`, replaces `AvailabilitySlot` rows atomically when `availability` is provided, and ignores `clinic_id`/`user_id` hijacking.
  - `GET /api/doctors/` returns paginated active-only doctors (`doctor.is_active=True`, `user.is_active=True`, `clinic.is_active=True`) with optional `specialty`, `city`, and `q` filters and no sensitive user fields.
- Updated `backend/accounts/management/commands/seed_dev_users.py` to idempotently seed `Clinic`, `Pharmacy`, and `Doctor` profiles for `dev_clinic`, `dev_pharmacy`, and `dev_doctor`.
- Added `DoctorProfileApiTests` (6 tests) in `backend/accounts/tests.py`.
- Updated `docs/database/retara.dbml` (`AVAILABILITY_SLOT`) and created `docs/api/doctors.md` (linked from `docs/api/auth.md`).

## Files touched
- `backend/accounts/models.py`
- `backend/accounts/admin.py`
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/management/commands/seed_dev_users.py`
- `backend/accounts/tests.py`
- `backend/accounts/migrations/0008_availabilityslot.py` (new)
- `docs/database/retara.dbml`
- `docs/api/doctors.md` (new)
- `docs/api/auth.md`
- `docs/ai/worklog/2026-12-12-umar-S1-15-doctor-profile-api.md` (new)

## How to run and verify
Against PostgreSQL 16 (`retara-db` via `docker compose up -d db`, using `config.settings`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py migrate`: passed (`Applying accounts.0008_availabilityslot... OK`).
- `backend\.venv\Scripts\python.exe backend\manage.py seed_dev_users`: passed (idempotent).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`Ran 67 tests in 138.459s — OK`).

## Decisions and assumptions
- Implemented `availability` using the ERD's `AVAILABILITY_SLOT` (`availability_slot`) table rather than adding a non-ERD column to `Doctor`, keeping Sprint 2 `APPOINTMENT` compatibility intact without implementing appointment booking.
- Accepted both `consultation_fee` and `fee` on `PATCH` and returned both in JSON for seamless frontend/spec compatibility.

## Problems met and how they were fixed
- Removed duplicate `AVAILABILITY_SLOT` blocks generated during DBML edit before running final checks.

## Open issues / next steps
- Build the Doctor profile management UI (`RET-34 / S1-16`) against `/api/doctors/me/profile/`.
