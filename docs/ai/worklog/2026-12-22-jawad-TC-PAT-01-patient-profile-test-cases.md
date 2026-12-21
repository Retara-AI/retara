# TC-PAT-01 - Patient Profile Test Case Table (PAT-01 / RET-100)

- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-TC-PAT-01-patient-profile-test-cases` / local review
- Base commit: `e63a724`

## What I changed

Created a 34-case matrix using Jawad's Sprint 2 TC-AUTH-03 format and the
D-06 member-report convention. The four groups cover 8 functional, 8 validation,
8 security and data integrity, and 10 frontend cases. After targeted verification
of case 013, all 34 passed. AC1 (add and edit) maps to 17 cases and AC2 (validate and save)
to 27. Ten cases support both criteria.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/testcases/TC-PAT-01-jawad-patient-profile-test-cases.md`
- `docs/ai/worklog/2026-12-22-jawad-TC-PAT-01-patient-profile-test-cases.md`

## How to run and verify

- `git status -sb` showed the requested branch and a clean initial tree.
  `git log -5 --oneline` confirmed SD-PAT-01 (`e63a724`, #112), S2-28
  (`e84682c`, #111), S2-27 (`d65d29e`, #110) and S2-26 (`b0ae12d`, #109).
- Compared the matrix with the Sprint 2 criteria, SD-PAT-01, API contracts,
  Django routing, permissions, exceptions, model, serializer and view, and
  the Patient shell, page, form and client. Checked success `200`, validation
  and parsing `400`, session `401`, permission and CSRF `403`, and method
  `405` against the implementation and assertions. Rollback checks use
  exceptions and stored state.
- Python structural checks: 001–034 sequential and unique, all matrix rows
  have ten populated cells, table widths consistent, inline code balanced,
  14 relative links resolved, status counts and both AC lists matched the rows.
  Compared the evidence index to Python AST method names and Node test titles:
  18 Django, 7 form and 4 client references matched; all used in the matrix.
- `git diff --check` and `git diff --no-index --check -- /dev/null <file>`
  for each new file: no whitespace errors. The latter reports differences
  for new files (exit 1); Windows Git warned about LF to CRLF conversion.

### Recorded execution evidence

- S2-26 model/API worklog and `backend/accounts/test_patient_profile.py`:
  initial profile coverage, extended in S2-28. S2-28 recorded 18/18 focused
  and 125/125 full Django passes, zero expected failures after the fix.
- S2-28 recorded 11/11 Node passes in `frontend/components/patient/profileForm.test.mjs`
  and `frontend/lib/api/patients.test.mjs`. Client requests used mocked fetch.
- S2-27 records Jawad's manual checks and live headless Chrome, including
  refresh and a PostgreSQL city check. S2-28 Chrome used mocked API responses
  for checks including error recovery, Cancel and optional clears.
- No full regression or manual UI rerun. The targeted check below is separate
  from the recorded S2-28 totals.

### Targeted verification: TC-PAT-01-013 (2026-12-22)

The initial evidence showed `female` in a form payload and a Django fixture.
To verify an actual write, ran only `GenderRoundTrip.test_female` using
Django `DiscoverRunner` and DRF `APITransactionTestCase` from `backend/`
via `.venv\Scripts\python.exe -B -`. The temporary harness ran from stdin.

1. Verified the active database was `test_retara_tc_pat_01_013_3bbfca79f6`
   on local PostgreSQL with autocommit enabled. Created a fictional active,
   verified Patient and confirmed no linked profile existed.
2. Used a Django session with CSRF enforcement. GET `/api/auth/csrf/` returned
   `204`. PATCH `/api/patients/me/profile/` with `{"gender":"female"}` and
   the matching CSRF header returned `200` with `patient.gender = "female"`.
3. GET `/api/patients/me/profile/` returned `200` with `patient.gender = "female"`.
4. Closed the connection and queried `patient` by `user_id` over a fresh
   PostgreSQL connection. Exactly one row matched, with `gender = 'female'`.

**Pass: 1/1 in 1.158s**, zero system check issues. Django destroyed the test
database; a follow-up `pg_database` query confirmed it was absent. The harness
ended with the process and left no file. No production code or test files changed.

## Decisions and assumptions

Used current S2-26 through S2-28 assignments despite older Sprint 2 task
numbers. Kept inputs in Test Steps and indexed exact test names for readability.
Followed D-015 and DBML for `User.full_name` despite the original ERD's
`PATIENT.full_name`. Retained the international phone contract (7–15 digits,
30 formatted characters maximum). No changes to implementation or contracts.

## Problems met and how they were fixed

Case 011 records the resolved S2-28 defect: `2000-1-1` previously returned
`200`. The strict date check now rejects it and four other nonconforming
formats with `400`. The regression passed without an expected-failure marker.

## Open issues / next steps

No matrix cases remain pending. Live browser verification of optional clears and a backend
`400` followed by retry remains unconfirmed. Responsive checks used emulated
widths; no physical-device keyboard or date-picker pass is claimed.
Both files are ready for review. No commit, push or history changes.
