# S2-29 - Doctor detail API (DISC-02 / RET-101)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-29-doctor-detail-api` / no PR

## What I changed
Added `GET /api/doctors/<int:doctor_id>/` with the public profile, clinic, city,
fee and upcoming scheduled availability. Shared directory access and visibility
checks with DISC-01. Added focused tests and API documentation.

## Files touched
- `backend/accounts/views.py`, `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `docs/api/doctors.md`
- `docs/ai/worklog/2026-12-22-jawad-S2-29-doctor-detail-api.md`

## How to run and verify
- `git status --short --branch`, `git log -1`, `git ls-remote --heads origin`: initially clean; HEAD and remote main both `b78338a`.
- Checked GitHub PRs, remote branches, local history and worklogs. No S2-32 / DOC-07 implementation or open review found. Used the confirmed task numbering.
- `docker ps`: healthy `retara-db`. Django connected to PostgreSQL 16.16. Migration history consistency passed with an empty migration plan. Database schema inspection found `availability_slot` and no appointment table.
- From `backend/`, `python manage.py check`, `python manage.py migrate --check` and `python manage.py makemigrations --check --dry-run` passed. No pending migrations or model changes.
- `python manage.py test accounts.tests.DoctorDetailApiTests accounts.tests.DoctorProfileApiTests --verbosity 1`: 11 passed in 20.690s. Django created and destroyed a separate PostgreSQL test database. Used fictional fixtures.
- `python manage.py test --verbosity 1`: shell timeout at 600 seconds after 77 progress dots; incomplete. Verified the isolated test database had no connections before restarting the suite with verbose output.
- `python -u manage.py test --verbosity 2 --noinput`: 111 tests passed in 481.622s, zero system check issues. Django recreated the leftover PostgreSQL `test_retara` database, applied this branch's migrations and destroyed the test database after the run. Development data remained untouched.
- `git diff --check HEAD` and the separate whitespace check on this untracked file passed with Windows line-ending warnings. Parsed the documented example as JSON and checked its field names against `serialize_public_doctor`.

## Decisions and assumptions
DISC-01 `GET /api/doctors/` uses `IsAuthenticated`, `PasswordChangeCompleted` and active checks on the doctor, doctor account, clinic and clinic administrator. The detail view shares these checks and returns the same 404 for all hidden and missing profiles. It wraps `serialize_public_doctor` in `doctor`, keeping DOC-01 private account fields out of the response.

Detail prefetches `AvailabilitySlot` rows with `slot_start >= timezone.now()` so elapsed and ongoing windows are omitted. Equal start times use the model's ID ordering. An empty schedule returns `[]`. Search retains its existing unfiltered schedule.

## Problems met and how they were fixed
Initially paused because `0008_availabilityslot` stores windows without status. The original ERD places reservation status on `APPOINTMENT`, absent from Django and the current DBML.

Jawad reported contradictory dependency descriptions and links in Jira RET-134 and RET-137. He clarified that S2-32 covers adding, editing and removing slots and approved proceeding with S2-29 using scheduled windows from DOC-01. The endpoint makes no booking guarantee. No slot management, booking logic, model or migration changes were introduced.

PAT-01 `accounts.0009_patient` is applied locally and absent from this branch. Django reported no history conflict. No database changes made.

## Open issues / next steps
Await Jawad's review. Reservation-aware availability would require a future booking contract.
