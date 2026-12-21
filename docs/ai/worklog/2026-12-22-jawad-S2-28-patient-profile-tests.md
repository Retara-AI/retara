# S2-28 - Patient profile testing (PAT-01 / RET-100)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-28-patient-profile-tests` / local review

## What I changed

Started clean at `d65d29e`. GitHub's PR head refs matched the local history:
S2-26 (#109, `b0ae12d`) followed by S2-27 (#110, `d65d29e`).

The nine existing Django tests cover initial GET without a row, creation,
partial PUT and clearing, name persistence, birthday age, invalid values,
protected keys, ownership and isolation, anonymous and other roles, CSRF,
one-to-one uniqueness, role validation and rollback on first save. The three
Node tests cover changed fields, age omission, combined validation errors
and a legacy blank name.

Added nine Django tests for gaps in legacy creation, name-only edits and
`/api/auth/me/`, partial PATCH persistence, optional clears, age zero and
leap-day birthdays, date format, field limits, international phones, invalid
edits to existing data, malformed requests, unsupported methods, the first-login
gate and rollback after both records have been written.

Added four form tests for first-save payloads, optional clears, Unicode lengths
and phone limits. Four client tests exercise `apiFetch` with mocked fetch:
uncached loading, session and CSRF handling, PATCH and server values, field
errors and retry, 401/403, unexpected responses and network failure.

## Files touched

- `backend/accounts/serializers.py` (approved date-format fix)
- `backend/accounts/test_patient_profile.py`
- `frontend/components/patient/profileForm.test.mjs`
- `frontend/lib/api/patients.test.mjs` (new)
- `docs/ai/worklog/2026-12-22-jawad-S2-28-patient-profile-tests.md` (new)

## How to run and verify

Docker PostgreSQL 16 was healthy. Django connected using project settings.
From `backend/`, prefix commands with `.venv\Scripts\python manage.py`:

- `showmigrations accounts`: through `[X] 0009_patient`. `migrate --plan`:
  no operations. `migrate --check` passed. `makemigrations --check --dry-run`:
  no changes. `check`: zero issues.
- After the approved fix, `test accounts.test_patient_profile`: 18/18 passed
  in 2.560s. `test`: 125/125 passed in 278.766s, including AUTH-03 and RBAC.
  Zero expected failures. Both runs created and destroyed the isolated
  PostgreSQL test database. The development database was unchanged.

From `frontend/`:

- `node --test components/patient/profileForm.test.mjs lib/api/patients.test.mjs`:
  11/11 passed on Node 26.13.1. Node warned about reparsing TypeScript as ESM.
- `npx tsc --noEmit`, `npm run lint` and `npm run build` passed. Set
  `NEXT_PUBLIC_LANDING_URL=http://localhost:3001` for the build process.
  The build included `/dashboard/patient/profile`. Restored generated
  `next-env.d.ts` changes.
- Temporary headless Chrome check against the production Next.js build with
  fictional, mocked API responses: verified both profile link targets, initial
  display, read-only age output, draft and header after a 400, successful retry,
  server age, updated header, Cancel without a write, and clearing all optional
  fields including the derived age display. No live browser-to-Django run here.
  Django tests independently exercised persistence.

From the repository root, `git diff --check` and equivalent `--no-index`
checks for both new files reported no whitespace errors. Git warned about
LF-to-CRLF conversion on Windows.

## Decisions and assumptions

Used Jawad's confirmed S2-28 assignment and the Sprint 2 PAT-01 criteria.
Followed D-015 and the current DBML for `User.full_name` despite the original
ERD's patient name column. Preserved the 7–15 digit international phone rule
and 30-character formatted limit. No new framework or dependency.

## Problems met and how they were fixed

`PATCH /api/patients/me/profile/` with `{"date_of_birth":"2000-1-1"}` returned
200. The serializer normalized it to `2000-01-01`, although `docs/api/patients.md`
specifies `YYYY-MM-DD`. Marked this regression `expectedFailure` to keep it
visible. A separate run with the marker disabled in memory failed with
`200 != 400` on isolated PostgreSQL `test_retara_s228_format`, then destroyed
that database. Before the fix, the focused run had 17 passes out of 18 and
the full run had 124 passes out of 125, each with this one expected failure.

With Jawad's approval, `PatientProfileSerializer` now checks the exact
`YYYY-MM-DD` shape before Django parses non-null birth dates. Removed
`expectedFailure`. The regression checks HTTP 400 for missing zero padding,
compact dates and week dates. Valid calendar dates, leap days, `null` clearing
and rejection of future dates passed with the existing date validators.

## Open issues / next steps

Profile creation, edits, validation and persistence verified. No remaining
known PAT-01 defect from this run. No changes to the ERD, schema, migrations,
phone validation, authentication, AUTH-03, UI or API contract.
