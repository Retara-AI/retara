# S1-19 - Create seed data of fake clinics and doctors for DISC-01
- Date: 2026-12-15
- Member: Jawad Ahmad
- AI tool and account: Antigravity IDE (Gemini)
- Branch / PR: `feature/jawad-S1-19-seed-data` / PR not opened yet (Ticket: S1-19 / https://github.com/Retara-AI/retara/issues/39, Parent story: DISC-01, Dependency: S1-11)

## What I changed
- Preserved and verified the idempotent Django management command `backend/accounts/management/commands/seed_clinics_doctors.py`:
  - Refuses execution when `DEBUG=False` (matching `seed_dev_users.py`).
  - Runs atomically (`transaction.atomic()`) using existing `Role` (`clinic_admin`, `doctor`), `User`, `Clinic`, and `Doctor` models strictly aligned with `docs/sprint1/diagrams/RetaraERD.pdf` and `docs/ai/DECISIONS.md` (no schema/migration changes, no unsupported fields).
  - Seeds 7 fictional clinics across 6 cities (`Lahore`, `Karachi`, `Islamabad`, `Rawalpindi`, `Faisalabad`, `Multan`): 6 active clinics and 1 inactive clinic (`Gulberg Legacy Eye Clinic`).
  - Seeds 20 fictional doctors across 9 ophthalmology specialties (`Cataract & Refractive Surgery`, `Cornea & External Disease`, `General Ophthalmology`, `Glaucoma`, `Medical Retina`, `Neuro-Ophthalmology`, `Oculoplastics`, `Pediatric Ophthalmology`, `Vitreoretinal Surgery`), preserving valid `Clinic.admin_user`, `Doctor.user`, `Doctor.clinic`, and `User.created_by` foreign keys and roles.
  - Includes 16 fully active searchable doctors (spanning 2 pages at `PAGE_SIZE = 10` for pagination testing) and 4 records excluded from active search covering all inactive conditions (`doctor.is_active=False`, `user.is_active=False`, both `False`, and active doctor `Dr. Faisal Hameed` assigned to inactive `Gulberg Legacy Eye Clinic`).
  - Uses `@retara.local` fictional emails, `+92-*-55501XX` dummy phone numbers, `PMDC-RET-*` dummy license numbers, unusable passwords (`make_password(None)`), and dispatches zero emails.
  - Uses `get_or_create` on unique `User.username`, `Clinic.admin_user`, and `Doctor.user` so repeated runs do not create duplicates or overwrite existing/unrelated records.
- Updated `SeedClinicsDoctorsCommandTests` in `backend/accounts/tests.py` (5 automated tests total):
  - `test_seed_clinics_doctors_creates_valid_relationships_and_roles`
  - `test_seed_clinics_doctors_diversity_active_inactive_and_pagination`
  - `test_seed_clinics_doctors_is_idempotent`
  - `test_seed_clinics_doctors_refuses_when_debug_false`
  - `test_seed_clinics_doctors_preserves_unrelated_and_existing_records` (added to verify pre-existing `seed_dev_users` rows and modified seeded rows are preserved on re-run, and that `Dr. Faisal Hameed` is active on an inactive clinic).

## Files touched
- `backend/accounts/management/commands/seed_clinics_doctors.py` (new)
- `backend/accounts/tests.py` (modified)
- `docs/ai/worklog/2026-12-14-jawad-S1-19-seed-clinics-doctors.md` (updated)

## How to run and verify
Against Docker Compose PostgreSQL 16 (`retara-db` container running `postgres:16` on `localhost:5432`):
- `docker ps --filter "name=retara-db" --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"`: `retara-db` (`postgres:16`) Up and healthy on `0.0.0.0:5432->5432/tcp`.
- `backend\.venv\Scripts\python.exe backend\manage.py check`: `System check identified no issues (0 silenced).`
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: `No changes detected`
- `backend\.venv\Scripts\python.exe backend\manage.py showmigrations accounts`: `0001_initial` through `0008_availabilityslot` all `[X]` applied.
- `backend\.venv\Scripts\python.exe backend\manage.py migrate`: `No migrations to apply.`
- `backend\.venv\Scripts\python.exe backend\manage.py seed_clinics_doctors` (repeated runs against live PostgreSQL `retara`):
  - Both executions printed `Seed summary: clinics created=0, existing=7; doctors created=0, existing=20.` with zero duplicates created.
- Live PostgreSQL verification via `backend\.venv\Scripts\python.exe backend\manage.py shell -c "..."`:
  - `DB Engine: django.db.backends.postgresql` (`NAME='retara'`, `HOST='localhost'`)
  - `Clinics total: 7 active: 6 inactive: 1`
  - `Doctors total: 20 active_profile: 18 inactive_profile: 2`
  - `Doctors active_user: 18 inactive_user: 2`
  - `Doctors active_clinic: 19 inactive_clinic: 1`
  - `Searchable doctors: 16`
  - `Clinic cities: ['Faisalabad', 'Islamabad', 'Karachi', 'Lahore', 'Multan', 'Rawalpindi']`
  - `Doctor cities (all): ['Faisalabad', 'Islamabad', 'Karachi', 'Lahore', 'Multan', 'Rawalpindi']`
  - `Doctor specialties (all): ['Cataract & Refractive Surgery', 'Cornea & External Disease', 'General Ophthalmology', 'Glaucoma', 'Medical Retina', 'Neuro-Ophthalmology', 'Oculoplastics', 'Pediatric Ophthalmology', 'Vitreoretinal Surgery']`
  - `Clinic admin roles`: all `'clinic_admin'`; `Doctor user roles`: all `'doctor'`
  - `FK created_by mismatch: 0`, `Null clinic: 0`, `Null user: 0`, `Null admin_user: 0`
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.SeedClinicsDoctorsCommandTests --verbosity=2` (before adding 5th test): `Ran 4 tests in 4.460s — OK` on PostgreSQL `test_retara`.
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2` (after final edit): `Ran 73 tests in 217.258s — OK` on PostgreSQL `test_retara` (all 68 pre-existing tests + all 5 tests in `SeedClinicsDoctorsCommandTests`).

## Decisions and assumptions
- Kept `seed_clinics_doctors` as a dedicated command rather than modifying `seed_dev_users.py`, because `SeedDevUsersCommandTests.test_seed_dev_users_idempotent_in_debug` asserts `User.objects.count() == 5`.
- Seeded clinic admin and doctor users with unusable passwords (`make_password(None)`) and `is_email_verified=True` (no emails sent), since these fictional accounts are for DISC-01 search/filtering/pagination testing while `seed_dev_users` provides interactive login accounts.
- Enforced `DEBUG=True` consistent with `seed_dev_users.py` so fictional data cannot be seeded when `DEBUG=False`.
- Left `AvailabilitySlot` seeding, search API changes, and frontend screens out of scope per S1-19 boundaries.

## Problems met and how they were fixed
- In the test environment, direct TCP connections to `localhost:5432` and the Docker engine pipe required running outside the restricted network sandbox; commands accessing `retara-db` and PostgreSQL ran cleanly once permitted, and `backend/accounts/tests.py` was expanded with `test_seed_clinics_doctors_preserves_unrelated_and_existing_records` to explicitly cover preservation of unrelated and modified existing records.

## Open issues / next steps
- Human review of the uncommitted changes on `feature/jawad-S1-19-seed-data`, followed by commit, push, and PR referencing `Closes #39`.
