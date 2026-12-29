# TC-PAT-02: Test Cases for PAT-02 (Patient Health Information)

- **Ticket**: `RET-173 / TC-PAT-02`
- **Sprint**: Sprint 2 (`PAT-02`: Patient health information — optional fields & owner/authorized doctor access)
- **Related Tickets**: `RET-172` (`SD-PAT-02`), `RET-145` (`S2-40`), `RET-146` (`S2-41`), `RET-147` (`S2-42`)
- **Author**: Muhammad Umar Zarar
- **Branch**: `docs/RET-173-tc-pat-02-test-case-table`

---

## 1. Test Environment & Execution Summary

| Layer | Tooling / Configuration | Verification Command | Observed Result |
|---|---|---|---|
| **Database** | PostgreSQL 16 (`docker-compose.yml`, `retara-db`) | `docker compose up -d db` | Healthy on `localhost:5432` |
| **Backend Automated Suite** | Django 5.2.20 + DRF (`config.settings`, `test_retara`, `accounts.0010_patient_health_info`) | `backend\.venv\Scripts\python.exe backend\manage.py test accounts.test_patient_profile --verbosity=2` | **`Ran 22 tests in 1.719s — OK`** (`4/4` `PatientHealthInfoTests` + `18/18` `PatientProfileTests`) |
| **Migrations & System Check** | Django migration loader | `manage.py check` & `manage.py makemigrations --check --dry-run` | `0 issues`, `No changes detected` |
| **Frontend Automated Suite** | Node.js `node:test` (`profileForm.test.mjs`, `patients.test.mjs`) | `node --test components/patient/profileForm.test.mjs lib/api/patients.test.mjs` | **`13/13` passed in `339.78ms`** (`8/8` `profileForm.test.mjs` + `5/5` `patients.test.mjs`) |
| **ESLint, TypeScript & Build** | ESLint 9 + Next.js `typegen` + `tsc` + `Turbopack` (`frontend/`) | `npm run lint`, `npx next typegen`, `npx tsc --noEmit`, `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build` | `0` lint/TS errors; **`28/28` routes emitted**, including `/dashboard/patient/profile` |
| **Manual Browser E2E** | Chrome against `http://localhost:3000/dashboard/patient/profile` (`dev_patient`) | Interactive save, reload persistence, optional clearing, and privacy note checklist (`TC-PAT-02-07`) | **Pending Manual Check** (UI implemented & build-verified in `RET-146`; live browser E2E run pending) |

---

## 2. PAT-02 Test Coverage Summary

| Coverage Group | Scope Covered | Test Case IDs | Verification Basis | Count & Status |
|---|---|---|---|---|
| **Backend Health Info API (`PatientHealthInfoTests`)** | Save/clear optional fields, invalid types & max lengths (`400`), authorized doctor read (`200`), strict RBAC (`401`/`403`/`404`) | `TC-PAT-02-01` – `TC-PAT-02-04` | Executed in `RET-147` (`test/RET-147-test-health-information`) on PostgreSQL 16 | **4 / 4 Pass** |
| **Backend Patient Profile Regression (`PatientProfileTests`)** | `PAT-01` personal/contact profile CRUD, age, CSRF, rollback, and role isolation | `PAT-01` regression | Executed in same PostgreSQL 16 test run (`22/22` total in `1.719s`) | **18 / 18 Pass** |
| **Frontend Form & API Client (`profileForm.test.mjs`, `patients.test.mjs`)** | Health info diffing/trimming/clearing/max-length validation (`8/8`) and API normalization/CSRF/error handling (`5/5`) | `TC-PAT-02-05` – `TC-PAT-02-06` | Executed in `RET-147` (`node --test`, `339.78ms`) + `lint`/`typegen`/`tsc`/`build` | **13 / 13 Pass** |
| **Manual Browser E2E (`/dashboard/patient/profile`)** | Interactive Health information section, privacy notice, save, reload persistence, and optional clearing | `TC-PAT-02-07` | UI implemented & built (`28/28` routes) in `RET-146`; live browser run pending | **1 Pending Manual Check** |

*Table 1: PAT-02 Patient Health Information Test Coverage Summary (RET-173 / TC-PAT-02).*

---

## 3. PAT-02 Test Case Matrix

| Test Case ID | Story / Backlog ID | Test Scenario / Title | Category | Preconditions & Test Input | Execution Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|---|
| `TC-PAT-02-01` | `PAT-02` / `RET-145` | Patient saves and clears optional health information fields | Positive | Authenticated `patient` (`health_pat`); payload with `diabetes: true`, `hypertension: false`, padded `allergies`, `medications`, `health_notes`, then clear payload (`null` / `""`) | 1. `PATCH /api/patients/me/profile/` with health fields. 2. `PATCH` with `null` / `""` to clear all 5 fields. | First `PATCH` returns `200 OK` with booleans and trimmed strings persisted; clear `PATCH` resets `diabetes`/`hypertension` to `null` and text fields to `""`. | `PatientHealthInfoTests.test_patient_saves_and_clears_optional_health_information` passed on PostgreSQL 16. | Pass |
| `TC-PAT-02-02` | `PAT-02` / `RET-145` | Reject invalid boolean types and oversized health text fields | Negative / Validation | Authenticated `patient`; invalid values: `diabetes="yes"`, `hypertension=1`, `allergies` (`1001` chars), `medications` (`1001` chars), `health_notes` (`2001` chars) | 1. `PATCH /api/patients/me/profile/` for each invalid field value. | Each request rejected with `400 Bad Request`, `code="validation_error"`, and field error under `fields[field]`. | `PatientHealthInfoTests.test_health_information_rejects_invalid_types_and_oversized_text` passed on PostgreSQL 16. | Pass |
| `TC-PAT-02-03` | `PAT-02` / `RET-145` | Authorized doctor can read patient health information | Positive | `Patient` row for `health_pat` with saved health info; authenticated `doctor` (`health_doc`) | 1. `GET /api/doctors/patients/<patient_id>/health-info/` as `health_doc`. | `200 OK` with `health_info` containing `patient_id`, `full_name`, `diabetes`, `hypertension`, `allergies`, `medications`, and `health_notes`. | `PatientHealthInfoTests.test_authorized_doctor_can_read_patient_health_info` passed on PostgreSQL 16. | Pass |
| `TC-PAT-02-04` | `PAT-02` / `RET-145` | Strict access control and `404` handling on doctor health-info endpoint | Security / RBAC | Anonymous client, `other_health_pat`, `clinic_admin`, `pharmacy_user`, `super_admin`, pending `doctor`, missing ID `999999`, inactive patient | 1. `GET /api/doctors/patients/<id>/health-info/` anonymously and as non-doctor roles. 2. `GET` as pending-password-change doctor. 3. `GET` `999999` and inactive patient as `health_doc`. | Anonymous returns `401 not_authenticated`; non-doctors return `403 forbidden`; pending doctor returns `403 password_change_required`; missing & inactive patient return `404 patient_not_found`. | `PatientHealthInfoTests.test_doctor_health_info_access_control_and_not_found` passed on PostgreSQL 16. | Pass |
| `TC-PAT-02-05` | `PAT-02` / `RET-146` | Frontend `prepareProfile` trims, clears, and validates health info lengths | Positive / Validation | `frontend/components/patient/profileForm.test.mjs` (`8` tests) | 1. Run `node --test components/patient/profileForm.test.mjs`. | Trims `allergies`, `medications`, `health_notes`; clears to `null`/`""`; rejects `> 1000` / `> 2000` chars; preserves all `PAT-01` behaviors. | `profileForm.test.mjs`: **`8/8` passed** (`prepareProfile` health info & `PAT-01` assertions all green). | Pass |
| `TC-PAT-02-06` | `PAT-02` / `RET-146` | Frontend `requestPatientProfile` sends CSRF `PATCH` and normalizes optional health fields | Positive / Resilience | `frontend/lib/api/patients.test.mjs` (`5` tests) | 1. Run `node --test lib/api/patients.test.mjs`. 2. Run `lint`, `typegen`, `tsc`, and `next build`. | Missing optional health fields normalize safely to `null`/`""`; `PATCH` sends `X-CSRFToken`; lint/typecheck/`28/28` build pass. | `patients.test.mjs`: **`5/5` passed** (`13/13` total in `339.78ms`); `lint`, `typegen`, `tsc`, and `28/28` `next build` passed. | Pass |
| `TC-PAT-02-07` | `PAT-02` / `RET-146` | Interactive `/dashboard/patient/profile` Health information form E2E | E2E / UI | Authenticated `dev_patient` (`dev-only-pass-123`) on `http://localhost:3000/dashboard/patient/profile` with `RET-145` backend running | 1. Open `/dashboard/patient/profile` and click **Edit profile**. 2. Verify privacy note (`role="note"`). 3. Save `Diabetes=Yes`, `Hypertension=No`, `Allergies`, `Medications`, `Health notes`. 4. Reload page. 5. Reset to `Not specified` and clear text. | `"Profile saved."` banner renders; saved health fields persist across reload; clearing resets fields to `"Not specified"`. | UI implemented & built cleanly (`RET-146` / `RET-147`); live browser E2E run pending. | Pending Manual Check |

*Table 2: PAT-02 Patient Health Information Test Case Matrix (RET-173 / TC-PAT-02).*
