# RET-29 / S1-11 - Design Clinic, Pharmacy and Doctor tables
- Date: 2026-12-11
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-29-database-design` / not opened yet

## What I changed
- Added `Clinic`, `Pharmacy`, and `Doctor` models to `backend/accounts/models.py` aligned with `docs/sprint1/diagrams/RetaraERD.pdf`:
  - `Clinic` (`db_table = "clinic"`): `admin_user` (`OneToOneField` to `settings.AUTH_USER_MODEL`, `on_delete=PROTECT`, `related_name="administered_clinic"`), `name`, `city`, `address`, `phone`, `contact_email`, `description`, `is_active`, `profile_completed_at`, `created_at`, `updated_at`.
  - `Pharmacy` (`db_table = "pharmacy"`): `user` (`OneToOneField` to `settings.AUTH_USER_MODEL`, `on_delete=PROTECT`, `related_name="pharmacy"`), `name`, `city`, `address`, `phone`, `is_active`, `profile_completed_at`, `created_at`, `updated_at`.
  - `Doctor` (`db_table = "doctor"`): `user` (`OneToOneField` to `settings.AUTH_USER_MODEL`, `on_delete=PROTECT`, `related_name="doctor_profile"`), `clinic` (`ForeignKey` to `Clinic`, `on_delete=PROTECT`, `related_name="doctors"`), `full_name`, `specialty`, `city`, `consultation_fee` (`DecimalField(10, 2)` with `CheckConstraint` `doctor_consultation_fee_gte_0`), `license_number` (non-unique per ERD), `experience_years` (`PositiveSmallIntegerField`), `bio`, `is_active`, `created_at`, `updated_at`.
  - Added shared `_validate_user_role()` helper enforced in both `clean()` and `save()` so `Clinic`, `Pharmacy`, and `Doctor` only link to `clinic_admin`, `pharmacy_user`, and `doctor` users respectively.
  - Added atomic `User.full_name` <-> `Doctor.full_name` synchronization in `User.save()` (short-circuiting on `update_fields` before inspecting `role` so unrelated saves on uncached Doctor users incur zero extra queries) and `Doctor.save()`.
- Generated additive migration `backend/accounts/migrations/0006_clinic_pharmacy_doctor.py` depending on `accounts.0005_user_full_name` (existing migrations `0001`–`0005` untouched).
- Registered `ClinicAdmin`, `PharmacyAdmin`, and `DoctorAdmin` in `backend/accounts/admin.py`.
- Updated `docs/database/retara.dbml` with `USERS.full_name` and the `CLINIC`, `PHARMACY`, and `DOCTOR` tables.
- Added `OrganizationAndDoctorModelTests` (10 tests) in `backend/accounts/tests.py` covering table names, relationships, defaults, 1:1 DB uniqueness, `PROTECT` deletion, role validation on `clean()` and `save()`, fee/experience non-negative constraints, non-unique `license_number`, atomic `full_name` sync, bidirectional `is_active` independence, and `assertNumQueries(1)` on unrelated `User.save(update_fields=["last_login"])`.

## Files touched
- `backend/accounts/models.py`
- `backend/accounts/admin.py`
- `backend/accounts/migrations/0006_clinic_pharmacy_doctor.py` (new)
- `backend/accounts/tests.py`
- `docs/database/retara.dbml`
- `docs/ai/worklog/2026-12-11-umar-S1-11-clinic-pharmacy-doctor-tables.md` (new)

## How to run and verify
Against PostgreSQL 16 (`retara-db` via `docker compose up -d db`, using default `config.settings`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py migrate`: passed (all migrations including `accounts.0006_clinic_pharmacy_doctor` applied on PostgreSQL).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`Ran 52 tests in 79.468s — OK` on PostgreSQL `test_retara`: 42 existing tests + 10 tests in `OrganizationAndDoctorModelTests`).

## Decisions and assumptions
- Followed all approved RET-29 / S1-11 decisions: `Clinic`, `Pharmacy`, and `Doctor` live in `accounts` with explicit `db_table` values `clinic`, `pharmacy`, and `doctor`; `PROTECT` on all FKs/O2Os; no `license_number` unique constraint; no availability field or `AVAILABILITY_SLOT` table (deferred to RET-33 / S1-15).
- `User.full_name` is treated as canonical: creating a `Doctor` with blank `full_name` inherits `user.full_name`; updating either `User.full_name` or `Doctor.full_name` synchronizes both inside `transaction.atomic()` without adding extra queries to `LoginView` (`update_fields=["last_login"]`).
- Organization text fields (`name`, `city`, `address`, `phone`, etc.) default to `""` (`blank=True`) so `ADM-01` (`RET-30` / `S1-12`) can create `Clinic`/`Pharmacy` records on account creation before `CLN-01`/`PHM-01` completes the profile (`profile_completed_at`).

## Problems met and how they were fixed
- Local Python had Django 6.0.5 without `requirements.txt` packages, and `backend/.venv` did not exist yet; created gitignored `backend/.venv` and installed `backend/requirements.txt` (`Django 5.2.20`, `djangorestframework 3.18.3`, `psycopg 3.3.10`, `python-dotenv 1.2.4`, `django-cors-headers 4.9.0`).
- Initially `User.save()` evaluated `self.role.code == RoleCode.DOCTOR` before checking `update_fields`; reordered `should_sync_doctor` so `(update_fields is None or "full_name" in update_fields)` short-circuits first, avoiding an unnecessary `Role` query when saving unrelated fields on an uncached `Doctor` user.
- Verified `migrate` and all 52 tests against live PostgreSQL 16 (`retara-db` container running via `docker compose up -d db`).

## Open issues / next steps
- Implement `RET-30 / S1-12` (Super Admin account creation API) and `RET-33 / S1-15` (doctor profile & availability) on top of these tables.
