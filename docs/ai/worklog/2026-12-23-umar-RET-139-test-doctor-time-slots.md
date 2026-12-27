# RET-139 / S2-34 - Test doctor time slots
- Date: 2026-12-23
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `test/RET-139-test-doctor-time-slots` / PR not opened yet

## What I changed
- Added `DoctorAvailabilitySlotApiTests` (**5 test methods**) in `backend/accounts/tests.py` covering `DoctorMeSlotListCreateView` (`GET`, `POST /api/doctors/me/slots/`) and `DoctorMeSlotDetailView` (`PATCH`, `PUT`, `DELETE /api/doctors/me/slots/<slot_id>/`):
  1. `test_authorization_enforcement`: `401 not_authenticated` for anonymous `GET`/`POST`, `403 forbidden` for non-doctor (`patient`), and `403 password_change_required` for a pending-password-change doctor.
  2. `test_list_returns_only_own_slots_ordered_by_start_and_id`: returns only the authenticated doctor's slots ordered by `slot_start, id` and excludes other doctors' slots.
  3. `test_create_slot_validation_and_overlap_rejection`: creates valid slot (`201`), rejects `slot_end <= slot_start` (`400 invalid_availability`), rejects overlapping slot (`400 overlapping_availability`), and allows adjacent non-overlapping slots (`201`).
  4. `test_edit_slot_self_non_collision_overlap_and_ownership`: partial `PATCH` without colliding with itself (`200`), full `PUT` (`200`), invalid range (`400 invalid_availability`), overlap with another owned slot (`400 overlapping_availability`), and `404 slot_not_found` for missing or another doctor's slot.
  5. `test_delete_slot_and_ownership_checks`: `404 slot_not_found` for missing or another doctor's slot (preserving foreign row), and `204 No Content` for owned slot deletion.
- Added zero-dependency frontend verification suite `frontend/tests/doctor-slots.test.mjs` (**4 test methods**) using Node's built-in `node:test` + `typescript.transpileModule`:
  1. `listMyDoctorSlots returns slots on 200 and flags 401/403 cleanly`
  2. `createMyDoctorSlot posts payload and surfaces overlapping_availability`
  3. `updateMyDoctorSlot and deleteMyDoctorSlot handle 200/204 and 404 slot_not_found`
  4. `DoctorAvailabilityManager and DoctorShell expose /doctor/availability without window.confirm`
- Left all production `backend/` and `frontend/` behavior untouched.

## Files touched
- `backend/accounts/tests.py` (added `DoctorAvailabilitySlotApiTests`)
- `frontend/tests/doctor-slots.test.mjs` (new)
- `docs/ai/worklog/2026-12-23-umar-RET-139-test-doctor-time-slots.md` (new)

## How to run and verify
### Backend (PostgreSQL 16 `retara-db`)
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.DoctorAvailabilitySlotApiTests accounts.tests.DoctorProfileApiTests accounts.tests.DoctorDetailApiTests accounts.tests.OrganizationAndDoctorModelTests --verbosity=2`: **`Ran 31 tests in 71.279s — OK`**
  - `DoctorAvailabilitySlotApiTests`: **5/5 passed**
  - `DoctorProfileApiTests`: **7/7 passed**
  - `DoctorDetailApiTests`: **9/9 passed**
  - `OrganizationAndDoctorModelTests`: **10/10 passed**

### Frontend (`frontend/`)
- `node --test tests/doctor-slots.test.mjs`: **`4/4` passed** (`0` failed, `0` skipped, `477.27ms`).
- `npm run lint`: passed (`0` errors, `0` warnings).
- `npx next typegen`: passed (`Types generated successfully`).
- `npx tsc --noEmit`: passed (`0` errors).
- `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build`: passed (`29/29` routes emitted, including `/doctor/availability`).

## Decisions and assumptions
- Used `datetime.fromisoformat(...)` in `test_edit_slot_self_non_collision_overlap_and_ownership` because Django's `TIME_ZONE` is `Asia/Karachi` (`+05:00`), so serialized ISO timestamps carry `+05:00` rather than `+00:00`.
- No production bugs were found.

## Problems met and how they were fixed
- Initial `test_edit_slot_self_non_collision_overlap_and_ownership` failed comparing `+05:00` string to `+00:00`; fixed to compare parsed timezone-aware `datetime.fromisoformat` objects, after which all `31/31` backend tests passed.

## Open issues / next steps
- Reuse these exact verified counts (`32/32` backend tests: `6/6` slot CRUD + `7/7` profile + `9/9` detail + `10/10` models; `5/5` frontend `doctor-slots.test.mjs`) in `RET-159` (`TC-DOC-07` test case table).

## PR Review Follow-Up (2026-12-27)
- Merged `feat/RET-137-availability-slot-api` into `test/RET-139-test-doctor-time-slots` (per user approval) to bring in the 45-minute minimum duration and future start time validation.
- Updated `DoctorProfileApiTests` (`backend/accounts/tests.py`) fixtures from `2026-12-20`/`2026-12-21` 30-minute slots to `2027-02-20`/`2027-02-21` 45-minute slots.
- Added `DoctorAvailabilitySlotApiTests.test_rejects_slots_under_45_minutes_and_past_start_times` (`backend/accounts/tests.py`) asserting `400 invalid_availability` for `< 45 min` and past start times on `POST`, `PATCH`, and `PUT`, and `201 Created` for exact `45`-minute future slots (`6/6` `DoctorAvailabilitySlotApiTests` passing).
- Added a 5th test in `frontend/tests/doctor-slots.test.mjs` (`createMyDoctorSlot and updateMyDoctorSlot reject <45-min and past-time 400 responses`, `5/5` passing in `465.44ms`).
- Verified against PostgreSQL 16 (`retara-db`):
  - `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.DoctorAvailabilitySlotApiTests accounts.tests.DoctorProfileApiTests accounts.tests.DoctorDetailApiTests accounts.tests.OrganizationAndDoctorModelTests --verbosity=2`: **`Ran 32 tests in 52.200s — OK`**.
  - `cd frontend && node --test tests/doctor-slots.test.mjs`: **`5/5` passed (`465.44ms`)**.
