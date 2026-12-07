# DISC-01 / CLN-02 - Doctor & clinic search and clinic doctor accounts (S1-17 to S1-21)
- Date: 2026-12-08
- Member: Jawad
- AI tool and account: opencode (mimo-v2.6-flash-free)
- Branch / PR: feature/jawad-landing-page-landing / pending

## What I changed
- Synced the branch with GitHub: fetched `origin/main` (6 new commits, login feature + Sprint 2
  docs) and merged it into `feature/jawad-landing-page-landing` with no conflicts. No existing
  work was overwritten.
- **S1-19 (seed data):** added `Clinic` and `DoctorProfile` models (both listed as Sprint 1
  tables in `docs/ai/ARCHITECTURE.md` but not yet implemented), migration
  `accounts/0003_clinic_doctorprofile_clinic_clinic_city_idx.py`, and the idempotent,
  DEBUG-guarded management command `seed_dev_clinics_doctors` (6 fake clinics, 12 fake doctors,
  links `dev_clinic` as the admin of the first clinic).
- **S1-20 (search API):** `GET /api/doctors/search/` (name/city/specialty, active doctors in
  active clinics only) and `GET /api/clinics/search/` (name/city, active clinics only), both
  paginated with the project-wide DRF `PageNumberPagination` (page size 10), session-auth only.
- **S1-17 (doctor account creation):** `POST /api/clinics/doctors/` for Clinic Administrators
  only; the clinic comes from the admin's own clinic (never from the request body), so a clinic
  can manage only its own doctors. Creates the `doctor` User with `created_by`, hashed random
  temporary password, `must_change_password=True`, and emails the initial credentials
  (console backend in development). `GET` on the same URL lists the clinic's active doctors.
- **S1-21 (search page):** `/dashboard/search` with Doctors/Clinics tabs, name/city/specialty
  fields (reusing `AuthField`), result cards, loading skeleton, empty/error states, pagination
  and the mandatory professional-care disclaimer.
- **S1-18 (doctor management page):** `/dashboard/doctors` for Clinic Administrators: doctor
  table (name, specialty, email, username), "Add doctor" form with validation, success/error
  banners, pagination, role gate and disclaimer.
- Shared workspace chrome extracted from `DashboardStub` into `components/workspace/WorkspaceShell`
  plus a `lib/useSession` hook, so the dashboard, search and doctors pages reuse one header,
  session guard and logout instead of duplicating them. Dashboard now links to both new pages
  ("Find eye care" for everyone, "Manage doctors" for Clinic Administrators).
- Docs: added the two tables to `docs/database/retara.dbml` and recorded decision D-011 in
  `docs/ai/DECISIONS.md`.
- Tests: 15 new backend tests (seed idempotency, search filters/active-only/pagination/auth,
  doctor creation permissions/scoping/email/duplicates/validation). Added
  `backend/config/settings_test.py` (in-memory SQLite, test-only) because PostgreSQL is not
  available on this machine.

## Files touched
- backend/accounts/models.py, serializers.py, views.py, urls.py, admin.py, tests.py
- backend/accounts/migrations/0003_clinic_doctorprofile_clinic_clinic_city_idx.py (new)
- backend/accounts/management/commands/seed_dev_clinics_doctors.py (new)
- backend/config/settings_test.py (new)
- frontend/lib/api/directory.ts (new), frontend/lib/useSession.ts (new)
- frontend/components/workspace/WorkspaceShell.tsx + .module.css (new)
- frontend/components/search/SearchPage.tsx + .module.css (new)
- frontend/components/doctors/DoctorsPage.tsx + .module.css (new)
- frontend/app/dashboard/search/page.tsx, frontend/app/dashboard/doctors/page.tsx (new)
- frontend/components/dashboard/DashboardStub.tsx + .module.css (refactored to shared shell; quick links added)
- docs/database/retara.dbml, docs/ai/DECISIONS.md

## How to run and verify
- Backend tests: `cd backend; .venv\Scripts\python.exe manage.py test accounts --settings=config.settings_test`
  → `Ran 31 tests ... OK` (16 pre-existing + 15 new).
- Migration check: `manage.py makemigrations --check --settings=config.settings_test` → `No changes detected`.
- Frontend: `cd frontend; npm run lint` → clean; `npm run build` → succeeds, routes
  `/dashboard/search` and `/dashboard/doctors` generated.
- Manual dev flow (with PostgreSQL): `python manage.py migrate`, then
  `python manage.py seed_dev_users` and `python manage.py seed_dev_clinics_doctors`
  (DEBUG=True), sign in as `dev_clinic`, open `/dashboard/doctors` to create a doctor and
  `/dashboard/search` to find seeded doctors/clinics. Credentials email prints to the terminal.

## Decisions and assumptions
- `Clinic.admin` (OneToOne -> User) links a Clinic Administrator to their clinic. This linkage
  is a prerequisite of CLN-02 and will need to be set by ADM-01 (Super Admin creates clinic
  accounts) when that ticket is implemented; the seed command links `dev_clinic` for now.
- A doctor is an `accounts.User` with role `doctor` plus a `DoctorProfile` holding first/last
  name, specialty and clinic; the displayed city comes from the clinic.
- "Active doctors" = `User.is_active` AND `Clinic.is_active` (an inactive/closed clinic is not
  discoverable).
- Search endpoints require an authenticated session (DRF default `IsAuthenticated`); patients
  sign in first, matching the existing app flow.
- Doctor accounts are created with a random temporary password emailed to the doctor and
  `must_change_password=True`, per the project rule "initial credentials are emailed; the user
  must change the password at first login".
- No new frontend dependencies were added; styling reuses the existing CSS-module tokens.

## Problems met and how they were fixed
- `makemigrations` hung: Django connects to PostgreSQL to read applied migrations and no
  database is reachable here (no Docker/psql, port 5432 closed). Fixed by adding the test-only
  `config/settings_test.py` (SQLite) and running migrations/tests with `--settings=config.settings_test`.
- ESLint `react-hooks/set-state-in-effect` rejected synchronous `setState` at the top of data
  fetch effects. Fixed by setting loading/error flags in event handlers and keeping only
  post-`await` state updates inside the effects.
- `npm run build` failed on `buildQuery` typing (interfaces lack an index signature); changed
  the parameter type to `object`.
- First seed test counted 13 doctor-role users instead of 12 (`seed_dev_users` also creates
  `dev_doctor`); assertion corrected.

## Open issues / next steps
- `/change-password` route does not exist yet (AUTH-11); `useSession` redirects there exactly
  like the previous dashboard code, so the redirect still 404s until that ticket lands.
- ADM-01 (Super Admin creates clinic accounts) should populate `Clinic.admin`; until then only
  seeded/dev clinics have an administrator.
- PostgreSQL was unavailable on this machine, so the suite was run on SQLite via
  `--settings=config.settings_test`; run `python manage.py test` against PostgreSQL once it is
  available (CI/teammate machine) to confirm parity.
