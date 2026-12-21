# TC-AUTH-03 - Password Reset Test Case Table (AUTH-03 / RET-99)
- Date: 2026-12-21
- Member: Jawad Ahmad
- AI tool and account: OpenCode (Big Pickle)
- Branch / PR: `feature/jawad-TC-AUTH-03-password-reset-test-cases` / PR not opened
- Base commit: `2e53e6c`

## Step 0 inspection summary
- Verified `git branch --show-current` returned `feature/jawad-TC-AUTH-03-password-reset-test-cases`, `git status --short --branch` was clean, and `git rev-parse HEAD` was `2e53e6c413211bc6d43c483b5b66e5891afbdf0d` before any changes.
- Read `AGENTS.md`, `backend/AGENTS.md`, `frontend/AGENTS.md`, `docs/ai/PROJECT_CONTEXT.md`, `docs/ai/DECISIONS.md`, `docs/api/auth.md`, and `docs/ai/worklog/_TEMPLATE.md`.
- Read the five newest worklogs by timestamp: S2-25 password reset tests, S2-24 password reset UI, S2-23 password reset API, Abdullah landing connection, and Abdullah AUTH-11 forced password change.
- Read the existing test-case convention at `docs/Member Reports/Umar Reports/Sprint1/testcases/D-06-umar-extended-test-cases.md` and its worklog. Followed the member-report folder pattern, metadata header, coverage summary, matrix, figure-style caption, and evidence-reference style.
- Cross-checked `backend/accounts/tests.py`, `views.py`, `serializers.py`, `models.py`, `config/settings.py`, `backend/accounts/urls.py`, `frontend/lib/api/auth.ts`, `ForgotPasswordForm.tsx`, `ResetPasswordForm.tsx`, `AuthField.tsx`, and the forgot/reset page wrappers.
- Confirmed no existing password-reset test-case table needed updating.

## What I changed
- Created `docs/Member Reports/Jawad Reports/Sprint2/testcases/TC-AUTH-03-jawad-password-reset-test-cases.md`.
- Added 52 test cases with the requested columns: Test Case ID, Requirement, Test Scenario, Preconditions, Test Steps, Expected Result, Actual Result, Test Type, Status, and Evidence or Test Reference.
- Covered all required groups: reset request, reset confirmation, authentication/security, all five roles, and frontend/accessibility.
- Used recorded evidence only. Distinguished `[A]` automated, `[M]` user-confirmed manual, `[S]` static review, `[U]` user-reported, and `[X]` unconfirmed outcomes.
- Preserved the 1-hour password-reset expiry and the unchanged 24-hour registration verification expiry.
- Kept the S2-25 patient reset retest as `Unconfirmed` because it was rate-limited before completion. S2-24 remains the last confirmed patient reset.
- Included no real credentials, tokens, patient identifiers, or sensitive values.
- Made no changes to backend/frontend production code, tests, migrations, database records, Docker files, environment settings, or dependencies.

## Files touched
- `docs/Member Reports/Jawad Reports/Sprint2/testcases/TC-AUTH-03-jawad-password-reset-test-cases.md` (new)
- `docs/ai/worklog/2026-12-21-jawad-TC-AUTH-03-password-reset-test-cases.md` (new)

## How to run and verify
(commands and the result you saw)
- `git branch --show-current` → `feature/jawad-TC-AUTH-03-password-reset-test-cases`.
- `git status --short --branch` before changes → clean tree.
- `git rev-parse HEAD` → `2e53e6c413211bc6d43c483b5b66e5891afbdf0d`.
- Evidence source: S2-25 final relevant automated suite recorded `Ran 54 tests`, `OK`, exit code `0` for `PasswordResetTests`, `PasswordResetConcurrencyTests`, `ForcedPasswordChangeTests`, `AuthApiTests`, `RegistrationApiTests`, `RoleAccessTests`, and `CsrfTrustedOriginTests`.
- `cd backend && .venv\Scripts\python.exe manage.py test --verbosity 1` → `Ran 103 tests in 277.797s`, `OK`, `Found 103 test(s)`, `System check identified no issues (0 silenced).` No tests or production code were changed for this ticket.
- Structural validation of the new matrix: `ROWS=52`, `BAD_COLUMN_ROWS=[]`, `IDS_SEQUENTIAL=True`, `STATUSES={'Pass': 47, 'Reviewed': 3, 'Unconfirmed': 1, 'Pending': 1}`, `TYPES={'Automated': 37, 'Manual': 12, 'Manual (static review)': 3}`.
- Sensitive-value scan: no `@retara.local`, example password strings, `token=abc`, or seeded developer usernames present. Both `1 hour` and `24 hours` retained in the table.
- `git diff --check` → exit `0`.

## Decisions and assumptions
- Placed the deliverable under `docs/Member Reports/Jawad Reports/Sprint2/testcases/`, matching the existing member-report test-case convention.
- Used `TC-AUTH-03-001` through `TC-AUTH-03-052` to avoid colliding with the S1 D-06 IDs.
- Treated automated backend evidence as authoritative for API behavior because the S2-25 suite is the most recent recorded execution.
- Treated frontend behavior as user-confirmed only where S2-24/S2-25 explicitly recorded a manual pass; otherwise marked `Reviewed`, `Pending`, or `Unconfirmed`.
- Split role evidence rather than collapsing it: all five roles have automated coverage, doctor has user-confirmed manual evidence, clinic/pharmacy have user-reported evidence, patient S2-24 is a pass, and patient S2-25 retest remains unconfirmed.
- Counted static review separately from executed passes. `Reviewed` is not reported as a pass.
- Did not install dependencies or create a frontend test runner.
- No commit, push, or merge was performed.

## Problems met and how they were fixed
- Nested Markdown code spans in several Actual Result cells could render incorrectly. Replaced those outer code spans with plain text while keeping the inner stable codes and endpoint names formatted.
- Automated structural parsing confirmed all 52 rows have exactly 10 columns and sequential IDs.
- No sensitive values were found in the final document.

## Open issues / next steps
- Execute the pending keyboard-only accessibility case (`TC-AUTH-03-051`) in a browser and record the result before marking it Pass.
- Add an interactive duplicate-submit check and dedicated request-new-link navigation check if the team requires more than static review evidence.
- Complete the S2-25 patient manual reset retest (`TC-AUTH-03-044`) after the reset throttle cooldown and only with an approved fictional account.
- If rendered evidence screenshots are needed for the report, attach them separately. No screenshots were invented here.
- No commit, push, or merge was performed. Manual review should focus on evidence labels, status counts, role-specific claims, and the unconfirmed patient retest.
