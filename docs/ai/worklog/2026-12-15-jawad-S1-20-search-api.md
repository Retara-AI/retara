# S1-20 - Doctor and clinic search API with pagination
- Date: 2026-12-15
- Member: Jawad Ahmad
- AI tool and account: Antigravity IDE (Gemini)
- Branch / PR: `feature/jawad-S1-20-search-api` / PR not opened yet (Ticket: S1-20 / https://github.com/Retara-AI/retara/issues/40, Parent story: DISC-01 / https://github.com/Retara-AI/retara/issues/53, Dependency: S1-19 / PR #85)

## What I changed
- **Existing functionality discovered**:
  - `backend/accounts/views.py` already included `DoctorListView` (`GET /api/doctors/`, `name="doctor-list"`) using `IsAuthenticated`, `PageNumberPagination` (`PAGE_SIZE = 10` in `backend/config/settings.py`), active filtering (`is_active=True`, `user__is_active=True`, `clinic__is_active=True`), `order_by("id")`, `select_related("user", "clinic")`, `prefetch_related("availability_slots")`, and query filters `specialty`, `city`, and `q`.
  - `backend/accounts/serializers.py` already included `serialize_public_doctor(doctor)` exposing public ERD-backed fields without private user or license data.
  - S1-19 seed data (`9daf51e`) was already present in this branch (`seed_clinics_doctors.py`, 7 clinics and 20 doctors, with 16 searchable doctors and 6 active clinics).
- **Doctor search completion (`DoctorListView` in `backend/accounts/views.py`)**:
  - Preserved `GET /api/doctors/`, `IsAuthenticated`, `order_by("id")`, `PageNumberPagination` (`PAGE_SIZE = 10`), `serialize_public_doctor`, and `q`, `city`, `specialty` filters.
  - Added optional `name` query parameter (`full_name__icontains`, case-insensitive partial matching) alongside `q`.
  - Added `clinic__admin_user__is_active=True` so doctors belonging to clinics with deactivated admin accounts are also excluded.
  - Extracted shared helpers `_extract_directory_filters` and `_paginate_directory` for consistent trimming, pagination, and response formatting across doctor and clinic search.
- **Clinic search implementation (`ClinicListView` in `backend/accounts/views.py`, `serialize_public_clinic` in `backend/accounts/serializers.py`, route in `backend/accounts/urls.py`)**:
  - Added `GET /api/clinics/` (`name="clinic-list"`) guarded by `IsAuthenticated`.
  - Filters strictly to active clinics with active admin accounts (`is_active=True`, `admin_user__is_active=True`), ordered deterministically by `id`.
  - Supports `name` (`name__icontains`), `city` (`city__icontains`), `specialty` (`Exists` subquery against eligible active doctors `is_active=True, user__is_active=True`), and `q` (`name`, `city`, `address`, or eligible active doctor `specialty`), all case-insensitive partial matches combinable with logical `AND`.
  - Uses `Exists(...)` and `Prefetch("doctors", queryset=eligible_doctors_qs, to_attr="active_doctors")` so clinics with multiple matching doctors never duplicate in results and queries remain constant (3 queries total).
  - Returns only public ERD-backed `Clinic` fields (`id`, `name`, `city`, `address`, `phone`, `contact_email`, `description`, `is_active`) plus derived active-doctor `specialties` and `doctor_count`, omitting `admin_user`, timestamps, and unapproved fields.
- **ERD compliance**:
  - No schema changes, no new model columns (no `specialty` column added to `Clinic`), and no changes to existing migrations (`0001`–`0008`). All attributes and relationships strictly follow `docs/sprint1/diagrams/RetaraERD.pdf` and `docs/ai/DECISIONS.md`.
- **API contract for S1-21**:
  - Documented full endpoint URLs, HTTP methods, auth, query parameters, filtering rules, pagination envelope, response field types, empty-result behavior, error responses, and verified sample JSON payloads in `docs/api/search.md`, and updated `docs/api/doctors.md` Section 2 to reference it.
- **Automated tests (`DoctorClinicSearchApiTests` in `backend/accounts/tests.py`)**:
  - Added 4 isolated test methods covering authentication/permissions, doctor & clinic name/city/specialty/`q`/combined/case-insensitive filters, active-only & linked-account deactivation exclusions, clinic specialty filtering via active doctors only, duplicate clinic prevention, query-count bounds (`assertNumQueries(3)`), public-field validation (no leaked private fields), deterministic `id` ordering across pages, pagination (`PAGE_SIZE = 10` on both endpoints), empty results, and invalid `page` parameters (`0`, `-1`, `abc`, `99` -> `404`).

## Files touched
- `backend/accounts/serializers.py` (modified: added `serialize_public_clinic`)
- `backend/accounts/views.py` (modified: extracted `_extract_directory_filters` and `_paginate_directory`, updated `DoctorListView`, added `ClinicListView`)
- `backend/accounts/urls.py` (modified: registered `clinics/` -> `clinic-list`)
- `backend/accounts/tests.py` (modified: added `DoctorClinicSearchApiTests`)
- `docs/api/search.md` (new: S1-20 / S1-21 search API specification)
- `docs/api/doctors.md` (modified: updated Section 2 and linked `docs/api/search.md`)
- `docs/ai/worklog/2026-12-15-jawad-S1-20-search-api.md` (new)

## How to run and verify
Against Docker Compose PostgreSQL 16 (`retara-db` container running `postgres:16` on `localhost:5432`):
- `docker ps --filter "name=retara-db" --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"`: `retara-db` (`postgres:16`) Up and healthy on `0.0.0.0:5432->5432/tcp`.
- `backend\.venv\Scripts\python.exe backend\manage.py showmigrations accounts`: `0001_initial` through `0008_availabilityslot` all `[X]` applied.
- `backend\.venv\Scripts\python.exe backend\manage.py check`: `System check identified no issues (0 silenced).`
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: `No changes detected`.
- Live PostgreSQL `retara` verification with S1-19 seed data via `APIClient(HTTP_HOST='localhost')` inside a rolled-back transaction:
  - `GET /api/doctors/` -> `count=16`, page 1 = `10` items, page 2 = `6` items; `?name=ayesha` -> `['Dr. Ayesha Raza']`; `?city=lahore&specialty=glaucoma` -> `['Dr. Bilal Siddiqui']`; `?page=0` -> `404 {"detail": "Invalid page."}`.
  - `GET /api/clinics/` -> `count=6` (all 6 active clinics; `Gulberg Legacy Eye Clinic` excluded); `?specialty=retina` -> `['Lahore Vision Care Center', 'Clifton Eye & Retina Clinic', 'Chenab Eye & Cornea Hospital']` (no duplicate for Clifton despite 2 retina doctors); `?city=lahore` -> `['Lahore Vision Care Center']`; `?name=sight` -> `['Islamabad Sight Institute']`; `?q=glaucoma` -> `['Lahore Vision Care Center', 'Clifton Eye & Retina Clinic', 'Multan Retina & Glaucoma Clinic']`; `?city=quetta` -> `200 {"count": 0, "next": null, "previous": null, "results": []}`; `?page=99` -> `404 {"detail": "Invalid page."}`.
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.DoctorClinicSearchApiTests --verbosity=2`: `Ran 4 tests in 59.262s — OK` on PostgreSQL `test_retara`.
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2` (after final code and test edits): `Ran 77 tests in 184.771s — OK` on PostgreSQL `test_retara`.

## Decisions and assumptions
- Preserved `permission_classes = [IsAuthenticated]` on `DoctorListView` and applied the same to `ClinicListView` so patients (and any authenticated Retara role) can search while anonymous visitors receive `401 not_authenticated`, matching the existing `S1-15` contract.
- Kept `PageNumberPagination` (`PAGE_SIZE = 10`) and DRF's default `404 {"detail": "Invalid page."}` response for invalid/out-of-range pages so behavior is uniform across both endpoints without altering shared exception handling in `accounts/exceptions.py`.
- Supported both `q` (broad search) and `name` (targeted name search) on both `/api/doctors/` and `/api/clinics/` so `S1-21` can bind dedicated search/filter inputs while keeping backwards compatibility with existing `?q=` callers.
- **Dependency status**: S1-19 commit `9daf51e` (`seed_clinics_doctors.py` and tests) was already present at the base of `feature/jawad-S1-20-search-api`. PR #85 was left untouched per ticket rules.

## Problems met and how they were fixed
- Direct TCP connections to PostgreSQL (`localhost:5432`) and the Docker named pipe hit Windows sandbox restrictions (`10013 Permission denied`), so Docker/PostgreSQL verification and test commands were executed with explicit user-permitted host access while `manage.py check` ran sandboxed.
- During live shell probing with `APIClient()`, default `HTTP_HOST='testserver'` was rejected by `ALLOWED_HOSTS`; passing `APIClient(HTTP_HOST='localhost')` resolved it (matching `APITestCase` behavior).

## Open issues / next steps
- Human review of uncommitted changes on `feature/jawad-S1-20-search-api` and PR status coordination with S1-19 (PR #85).
- Frontend search UI implementation belongs to `S1-21` using `docs/api/search.md`.
