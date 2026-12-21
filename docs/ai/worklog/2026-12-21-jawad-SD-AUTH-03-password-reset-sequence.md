# SD-AUTH-03 - Password Reset Sequence Diagram (AUTH-03 / RET-99)
- Date: 2026-12-21
- Member: Jawad Ahmad
- AI tool and account: OpenCode (Big Pickle)
- Branch / PR: `feature/jawad-SD-AUTH-03-password-reset-sequence` / PR not opened
- Base commit: `2e53e6c`

## Step 0 inspection summary
- Verified the current branch was `feature/jawad-SD-AUTH-03-password-reset-sequence` and the working tree was clean at `2e53e6c` before changes.
- Read `AGENTS.md`, `docs/ai/PROJECT_CONTEXT.md`, `docs/ai/DECISIONS.md`, `docs/ai/ARCHITECTURE.md`, `docs/api/auth.md`, `docs/ai/worklog/_TEMPLATE.md`, the five newest worklogs, and the S2-23 / S2-24 / S2-25 password-reset worklogs.
- Read the existing `D-03` account-creation sequence document and worklog for format, folder, caption, and participant-glossary conventions. Confirmed no existing `AUTH-03` / `RET-99` sequence diagram needed updating.
- Cross-checked the implemented flow in `backend/accounts/views.py`, `serializers.py`, `models.py`, `urls.py`, `config/settings.py`, `frontend/lib/api/auth.ts`, `frontend/components/auth/*.tsx`, and `backend/accounts/tests.py`.
- Confirmed no local Mermaid renderer was available (`mmdc` absent; `mermaid` and `@mermaid-js/mermaid-cli` absent from `frontend/` and `landing/`). No dependency was installed.

## What I changed
- Created `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-AUTH-03-password-reset-sequence.md`.
- Added two Mermaid `sequenceDiagram` figures:
  - **Figure 1** — forgot-password request, CSRF, throttling, generic known/unknown email response, token generation/storage, prior unused token invalidation, 1-hour expiry, and email delivery failure/success.
  - **Figure 2** — reset-link opening, password-policy bootstrap, client and server password validation, invalid/used/expired/superseded token rejection, atomic token consumption, `must_change_password=false` (`AUTH-11`), lockout clearing, existing-session invalidation, old-password rejection, and successful new-password login.
- Included a participant/lifeline glossary, implementation facts, an error/alternative-path table, and an implementation/test cross-check table.
- Preserved the team-approved **1-hour** password-reset expiry and explicitly noted that registration email verification remains **24 hours**.
- Included no real passwords, reset tokens, patient identifiers, or other sensitive values.
- Corrected all unescaped semicolons inside Mermaid message and note text after GitHub reported `Parse error on line 23`, replacing them with commas while preserving the sequence logic, participants, endpoints, validation scenarios, and 1-hour expiry.
- Made zero changes to backend/frontend production code, tests, migrations, database records, Docker configuration, or environment files.

## Files touched
- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-AUTH-03-password-reset-sequence.md` (new, then corrected for Mermaid semicolons)
- `docs/ai/worklog/2026-12-21-jawad-SD-AUTH-03-password-reset-sequence.md` (new, updated with the rendering issue and correction)

## How to run and verify
(commands and the result you saw)
- `git branch --show-current` → `feature/jawad-SD-AUTH-03-password-reset-sequence`.
- `git status --short --branch` before changes → clean tree on the requested branch.
- Mermaid source structural check: 2 fenced `mermaid` blocks; block 1 had 4 fragment openers / 4 `end`s; block 2 had 6 fragment openers / 6 `end`s; all five required participants present; no example password/token values found. Result: `STRUCTURE_OK`.
- Post-fix Mermaid scan: 0 semicolons inside either fenced `mermaid` block; fragment openers/ends still balanced at 4/4 and 6/6; all five required participants still present. Result: `NO_MERMAID_SEMICOLONS_OK` and `STRUCTURE_OK`. GitHub visual rendering was not re-verified in this environment.
- `cd backend && .venv/Scripts/python.exe manage.py test accounts.tests.PasswordResetTests accounts.tests.PasswordResetConcurrencyTests --verbosity 1` → `Ran 20 tests`, `OK`, exit `0`.
- `cd backend && .venv/Scripts/python.exe manage.py test --verbosity 1` → `Ran 103 tests`, `OK`, exit `0`.
- `git diff --check 2e53e6c -- .` → exit `0`.
- `git status --short --branch` → only the new diagram document and this worklog.

## Decisions and assumptions
- Placed the deliverable under `docs/Member Reports/Jawad Reports/Sprint2/diagrams/`, matching the current repository convention where sequence diagrams live in `docs/Member Reports/<member>/SprintN/diagrams/`.
- Used Mermaid `sequenceDiagram`, `alt`/`else`, `opt`, `Note`, and Figure captions, matching the existing `D-03` diagram format.
- Split the flow into two figures for readability rather than one oversized diagram; this is not a duplicate of any existing password-reset diagram.
- Used `Registered user` as the actor label requested by the ticket and documented that the same request form handles an unregistered email with an identical generic response.
- Documented session invalidation as an auth-hash consequence of `set_password()`, not as an explicit `django_session` delete in `PasswordResetConfirmView`.
- Omitted a committed PNG because the repository has no installed Mermaid rendering tool; the Mermaid source remains renderable by GitHub/Markdown viewers.
- No dependency was installed and no unrelated defect was fixed.

## Problems met and how they were fixed
- Windows PowerShell lacked `sed`; used dedicated file readers and Python-based checks instead.
- Mermaid CLI was unavailable in both Node apps; recorded the rendering limitation instead of installing a dependency.
- GitHub reported `Unable to render rich display — Parse error on line 23` for Figure 2. The cause was unescaped semicolons inside Mermaid message/note text, which Mermaid treats as statement separators. Replaced six semicolons with commas: client validation failure message, `validation_error`, `weak_password`, `BEGIN` lock order note, `set_password()` session note, and successful-login database action. No sequence logic was changed.
- The S2-25 worklog noted mojibake in reset response strings, but the reviewed `2e53e6c` file contains valid UTF-8 em dashes. Recorded the non-reproduction in the diagram document; no change was made.

## Open issues / next steps
- GitHub visual rendering has not been re-verified in this environment. Please refresh the GitHub preview to confirm the parse error is gone before reporting it as visually verified.
- If rendered PNGs are required for the report, approve installing/using `@mermaid-js/mermaid-cli` and generate images alongside the Markdown file.
- S2-25 recorded the patient reset retest as rate-limited/not confirmed; this diagram documents implemented behavior only and does not claim that manual outcome.
- No commit, push, or merge was performed. Manual review should focus on the generic response, 1-hour reset TTL versus unchanged 24-hour verification TTL, superseded-token handling, `AUTH-11` flag clearing, and session-auth-hash invalidation.
