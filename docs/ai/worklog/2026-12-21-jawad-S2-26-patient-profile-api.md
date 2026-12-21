# S2-26 - Patient profile model and API (PAT-01 / RET-100)
- Date: 2026-12-21
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-26-patient-profile-api` / local review, no PR

## What I changed

At clean base `9fa0f4c`, patients had a `User`, role, consent and authentication
records, and workspace access. The patient shell displayed `full_name` or
`username` from `/api/auth/me/`. There was no Patient table, profile endpoint
or frontend client for profile edits.

Added `Patient` with a unique protected link to `User`, date of birth, gender,
phone, city and timestamps. Age is computed on read. The first valid write
creates the row. A transaction locks the owner and saves the name and profile
together. Reads leave the database unchanged. No user backfill or reset.

`GET`, `PATCH` and `PUT` at `/api/patients/me/profile/` use the session,
`IsAuthenticated`, `PasswordChangeCompleted` and `IsPatient`. The serializer
rejects unknown or read-only inputs, including account email and privileges.
See [the API contract](../../api/patients.md) for examples and errors.

## Files touched

- `backend/accounts/{models,serializers,views,urls}.py`
- `backend/accounts/migrations/0009_patient.py`
- `backend/accounts/test_patient_profile.py`
- `docs/database/retara.dbml`, `docs/api/patients.md` and this worklog

## How to run and verify

Docker `retara-db` was healthy. Django connected to PostgreSQL on
`localhost:5432`. From `backend/`, use `.venv\Scripts\python manage.py`:

- `showmigrations accounts` and `migrate --plan`: through `0008` applied,
  nothing pending initially. `makemigrations --check --dry-run` clean.
- `makemigrations accounts --name patient` produced only `CreateModel Patient`.
  Reviewed the plan and applied `migrate accounts 0009_patient` successfully.
  `showmigrations accounts` confirmed `[X] 0009_patient`; `migrate --plan`
  empty and `makemigrations --check --dry-run` clean afterward.
- `check`: zero issues.
- `test accounts.test_patient_profile -v 2`: 9/9 passed in 2.155s on isolated
  PostgreSQL `test_retara`. Includes uniqueness, role, birthday, persistence,
  validation, rollback, ownership and CSRF tests.
- `test`: 99/99 passed in 392.600s, including authentication and RBAC.
  Django destroyed the isolated test database after the run.
- Checked the fictional request, response and validation example against the
  serializer using the documented date.

Manual verification with a fictional account:

1. Run `runserver`, fetch `/api/auth/csrf/`, then sign in as a verified Patient
   via `/api/auth/login/` with the CSRF header. Retain cookies and refresh
   `X-CSRFToken` from the current `csrftoken` for writes.
2. GET the profile, PATCH the example in the contract, PUT `{"city":"Multan"}`,
   then GET again. Check that all other values persist and `/api/auth/me/`
   reflects the name.
3. PATCH `{"email":"blocked@example.test"}` and expect `400`. Omit the CSRF
   header on a valid PATCH for `403`. Confirm another Patient sees only their
   details, a Doctor gets `403`, and a signed-out GET gets `401`.

## Decisions and assumptions

- Jawad confirmed the current S2-26 brief and schema. Use D-015's
  `User.full_name` despite the older ERD's `PATIENT.full_name`.
- Follow the doctor API's partial PUT behavior. Support incomplete profiles;
  clear optional text with `""` and birth date with `null`.
- The ERD limits phone to 30 characters. Assumed 7–15 digits with optional
  formatting for basic validation. No verification of phone ownership.

## Problems met and how they were fixed

The checked-in Sprint 2 report calls the API S2-21, the UI S2-22 and combined
password-reset/profile testing S2-26. Confirmed current numbering before
generating the migration. No changes to AUTH-03, AUTH-11 or existing migrations.
The local S2-23 through S2-25 branches also touch `accounts/views.py`; their
file lists show no competing accounts migration. Reviewed paths only.

## Open issues / next steps

S2-27 owns the UI. PAT-02 and PAT-03 can extend the same Patient model for
health details and pictures. Coordinate any parallel `accounts` migrations
from `0008` before integration. Manual browser verification remains separate.

## Post-rebase verification — 2026-12-22

- Confirmed the successful rebase onto `origin/main` (`99de716`). The branch
  started clean with one local commit, `bdb879e`. Reviewed `git diff
  origin/main...HEAD`: exactly the nine files listed above, 457 insertions
  and one deletion (the serializer import). `git diff --check` passed.
- AUTH-03 PRs #92–#96 are in the base. Only `accounts/views.py` overlaps
  their changes; the new imports and profile view leave reset logic intact.
  Password-reset tests, frontend and documentation are unchanged from the base.
- Docker `retara-db` (PostgreSQL 16) healthy; Django connected on `localhost:5432`.
  `showmigrations accounts` showed `[X] 0009_patient`. Inspected `patient`:
  all model columns present, `user_id` unique and referencing `accounts_user.id`.
- `check`: zero issues. `makemigrations --check --dry-run`: no changes.
  `migrate --plan`: no pending operations. No development database changes.
- `test accounts.test_patient_profile -v 2`: 9/9 passed in 1.678s.
  `test`: 116/116 passed in 346.144s, including authentication and RBAC.
  Each run created and destroyed its own isolated PostgreSQL `test_retara`.
- Reviewed session ownership, Patient permissions, CSRF, field validation
  and rejection of identifiers, email, passwords, privilege and verification
  fields. No blocking issue found. The live browser/proxy checks above remain
  manual; this verification used Django's test client.
