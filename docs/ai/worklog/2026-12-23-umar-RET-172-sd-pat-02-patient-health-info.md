# RET-172 / SD-PAT-02 - Sequence diagram for PAT-02 (Patient health information)
- Date: 2026-12-23
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `docs/RET-172-sd-pat-02-sequence-diagram` / PR not opened yet

## What I changed
- Authored `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-PAT-02-patient-health-info-sequence.md` matching the Sprint 2 `SD-CON-04` and `SD-DOC-07` template (metadata header, Participant / Lifeline Glossary, embedded PNG + italic figure caption, collapsible Mermaid `sequenceDiagram`, step-by-step narrative walkthrough, Error & Alternative Paths table, and codebase alignment notes).
- Rendered `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-PAT-02-patient-health-info-sequence.png` via `@mermaid-js/mermaid-cli` (`-b white -s 2`) using local Chrome.
- Covered the full `PAT-02` flow grounded in Retara's `Patient` model (`db_table = "patient"`), `PatientMeProfileView` (`/api/patients/me/profile/`), `PatientProfilePage.tsx` (`/dashboard/patient/profile`), and `docs/api/patients.md` (`S2-26`):
  1. Patient loading existing optional health information (nullable/blank defaults before first save, `IsAuthenticated`, `PasswordChangeCompleted`, `IsPatient`).
  2. Patient saving/updating optional health information (`diabetes`, `hypertension`, `allergies`, `medications`, `notes`) via `PATCH` with `X-CSRFToken`, `select_for_update` on `User`, and `update_or_create` inside `transaction.atomic()`.
  3. Authorized doctor viewing the patient's health information (`GET /api/doctors/patients/{patient_id}/health-info/`) with strict RBAC (`401` unauthenticated, `403` other patients / `clinic_admin` / `pharmacy_user`, `404` missing/unlinked).
- Left all `backend/` and `frontend/` source code untouched.

## Files touched
- `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-PAT-02-patient-health-info-sequence.md` (new)
- `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-PAT-02-patient-health-info-sequence.png` (new)
- `docs/ai/worklog/2026-12-23-umar-RET-172-sd-pat-02-patient-health-info.md` (new)

## How to run and verify
- Rendered PNG via `@mermaid-js/mermaid-cli` (`-b white -s 2`): exited `0`, verified non-empty PNG and visually inspected all 29 numbered steps and `alt` blocks.
- Ran `git diff --check` and `git status -s` to confirm clean Markdown and zero `backend/` or `frontend/` edits.

## Decisions and assumptions
- Grounded Sections 1–2 in the existing `PAT-01` (`S2-26`) `Patient` table and `/api/patients/me/profile/` contract, and clearly marked the optional clinical health fields and doctor-read endpoint (`GET /api/doctors/patients/<patient_id>/health-info/`) as Sprint 2 `PAT-02` additions.

## Problems met and how they were fixed
- None; `@mermaid-js/mermaid-cli` rendered cleanly on the first run.

## Open issues / next steps
- Use this diagram as the design reference for `PAT-02` backend model/API and frontend form implementation.
