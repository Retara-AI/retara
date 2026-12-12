# RET-49 / D-06 - Extended test cases for Sprint 1 stories
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-49-sprint1-extended-test-cases` / not opened yet

## What I changed
- Created `docs/sprint1/testcases/D-06-umar-extended-test-cases.md` containing:
  - Test Environment & Execution Summary (PostgreSQL 16 `retara-db`, Django 5.2.20 `manage.py test accounts`, Next.js 16 lint/build).
  - `Table 1`: Sprint 1 Story Coverage Summary mapping `AUTH-01`, `AUTH-02`, `AUTH-05 / RBAC`, `ADM-01 / RET-29`, and pending stories (`AUTH-11`, `CLN-02`, `DOC-01`, `DISC-01`).
  - `Table 2`: Extended Test Case Matrix (`TC-S1-01` through `TC-S1-26`) with IDs, story IDs, categories (`Positive`, `Negative / Validation`, `Security / RBAC`, `Edge Case`), preconditions/inputs, steps, expected results, actual results referencing exact `backend/accounts/tests.py` test methods, and statuses.
- Made zero modifications to `backend/` or `frontend/` application code.

## Files touched
- `docs/sprint1/testcases/D-06-umar-extended-test-cases.md` (new)
- `docs/ai/worklog/2026-12-12-umar-D-06-extended-test-cases.md` (new)

## How to run and verify
- Verified all referenced test class/method names and counts (`52` tests) directly against `backend/accounts/tests.py` and `docs/ai/worklog/2026-12-11-umar-S1-11-clinic-pharmacy-doctor-tables.md`.
- `git diff --check`: passed (exit code `0`, no whitespace issues).
- `git status --short`: confirmed only `docs/sprint1/testcases/D-06-umar-extended-test-cases.md` and this worklog file were added (plus pre-existing untracked `retara/`).

## Decisions and assumptions
- Placed `D-06-extended-test-cases.md` directly under `docs/sprint1/` alongside `role_permission_matrix.md`, using `Table 1` and `Table 2` captions matching the repo's caption style.
- Kept `TC-S1-01`–`TC-S1-25` grounded strictly in the 52 automated tests present on this branch, and marked `TC-S1-26` (`AUTH-11`, `CLN-02`, `DOC-01`, `DISC-01`) as `Pending` until those feature branches are merged.

## Problems met and how they were fixed
- None.

## Open issues / next steps
- Update `TC-S1-26` in `docs/sprint1/testcases/D-06-umar-extended-test-cases.md` with executed test method names once `AUTH-11`, `CLN-02`, `DOC-01`, and `DISC-01` are merged.
