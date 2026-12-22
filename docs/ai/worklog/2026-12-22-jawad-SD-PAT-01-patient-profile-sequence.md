# SD-PAT-01 - Patient Profile Sequence Diagram (PAT-01 / RET-100)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-SD-PAT-01-patient-profile-sequence` / local review
- Base commit: `e84682c`

## What I changed

Documented the implemented Patient profile in three numbered Mermaid figures:

1. Sign-in, shell access check, session-scoped GET, empty or saved details,
   derived age and display. A first read creates no Patient row.
2. Edit, Cancel, submit-time validation, changed-field PATCH, CSRF, success,
   header update, recoverable failures and authentication redirects.
3. Session, CSRF and permission checks, protected fields, date validation,
   owner lock and recheck, first insert or partial update, atomic name change,
   commit and rollback. PUT shares the partial PATCH handler.

Included a lifeline glossary, captions, error summary and implementation/test
references for both PAT-01 criteria: adding/editing the profile and validating
and saving input correctly. Documentation only. TC-PAT-01 is separate.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-PAT-01-patient-profile-sequence.md`
- `docs/ai/worklog/2026-12-22-jawad-SD-PAT-01-patient-profile-sequence.md`

## How to run and verify

- `git status --short --branch` initially showed the requested branch and a
  clean tree. `git log -3 --oneline` confirmed S2-28 (`e84682c`), S2-27
  (`d65d29e`) and S2-26 (`b0ae12d`), corresponding to PRs #111, #110 and #109.
- Compared paths, methods, `200`/`400`/`401`/`403` responses and field rules
  with Django routing, authentication, permissions, exception handling,
  `Patient`, `PatientProfileSerializer` and `PatientMeProfileView`. Checked
  `PatientShell`, `PatientProfilePage`, `profileForm`, `patients.ts`,
  `apiFetch`, Next.js rewrites and the backend and frontend profile tests.
  A Python check resolved all 16 cited Django test methods.
- Extract the three Mermaid fences, run `mermaid.parse` and `mermaid.render`
  on each in Chrome, then inspect the SVGs. All three passed with Mermaid
  11.12.2 in local headless Chrome (24, 21 and 26 numbered messages).
  Inspected a combined screenshot for legibility, fragment labels, return
  arrows and clipping. Fragment counts balanced and no Mermaid statement
  separators occurred in labels. Temporary rendering files stayed outside
  the repository. No dependencies installed. GitHub preview was not tested.
- `git diff --check` passed. Separate `git diff --no-index --check` comparisons
  against `/dev/null` cover the two untracked files. No whitespace errors.
  No application regression suite or manual UI retest for this documentation task.

## Decisions and assumptions

Followed Jawad's Sprint 2 `SD-AUTH-03-password-reset-sequence.md` Markdown
template, with embedded Mermaid source. Also consulted D-03, SD-AUTH-09,
`AGENTS.md`, `docs/ai/{PROJECT_CONTEXT,ARCHITECTURE,DECISIONS}.md`,
`docs/Sprints/report/Retara-Sprint2.docx`, `docs/Sprints/diagrams/RetaraERD.pdf`,
`docs/database/retara.dbml`, `docs/api/{patients,auth}.md`, the worklog
template, the five newest worklogs (S2-28, S2-27, S2-26, RET-150 and
TC-AUTH-03) and the SD-AUTH-03 rendering notes.

## Problems met and how they were fixed

- The report lists S2-21/S2-22 and combined testing under S2-26. Used the
  current S2-26/S2-27/S2-28 assignments and retained the PAT-01 criteria.
- The original ERD has `PATIENT.full_name`. Followed D-015, DBML and code:
  `User.full_name` is the single source. Preserved international phone rules.
- S2-28 rejects `2000-1-1` before calendar validation. The frontend checks
  edits on submit. Draft retention applies while the editor stays mounted;
  redirects can leave the page. Rollback tests assert database state and
  raised exceptions, so the diagram avoids promising a custom error body.

## Open issues / next steps

Ready for Jawad's review at the stated base. No outstanding diagram issue.
Recheck the figures if the dependency PRs change during review.
