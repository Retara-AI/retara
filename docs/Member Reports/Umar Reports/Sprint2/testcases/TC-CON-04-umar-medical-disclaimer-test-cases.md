# TC-CON-04: Test Cases for CON-04 (Medical Disclaimer on Results)

- **Ticket**: `RET-155 / TC-CON-04`
- **Sprint**: Sprint 2 (`CON-04`: Medical disclaimer on screening results and reports)
- **Related Tickets**: `RET-154` (`SD-CON-04`), `RET-143` (`S2-38`), `RET-144` (`S2-39`)
- **Author**: Muhammad Umar Zarar
- **Branch**: `docs/RET-155-tc-con-04-test-case-table`

---

## 1. Test Environment & Execution Summary

| Layer | Tooling / Configuration | Verification Command | Observed Result |
|---|---|---|---|
| **Component & Integration Suite** | Node.js `node:test` + `typescript.transpileModule` + `react-dom/server` (`frontend/tests/medical-disclaimer.test.mjs`) | `node --test tests/medical-disclaimer.test.mjs` | **`4/4` passed in `740.14ms`** (`0` failed, `0` skipped) |
| **ESLint & TypeScript** | ESLint 9 + Next.js `typegen` + `tsc` (`frontend/`) | `npm run lint`, `npx next typegen`, `npx tsc --noEmit` | `0` lint errors/warnings, `0` TypeScript errors |
| **Production Build** | Next.js 16.4.6 (`Turbopack`, `frontend/`) | `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build` | **`27/27` routes emitted**, including `/dashboard/patient` and `/dashboard/patient/screening` |
| **Manual Browser & Print Checks** | Chrome against `http://localhost:3000/dashboard/patient` & `/dashboard/patient/screening` | Interactive UI & `Ctrl+P` Print Preview checklist (`TC-CON-04-05` – `TC-CON-04-07`) | `/dashboard/patient` visually verified in `RET-143` (`Pass`); screening result step & Print Preview pending final manual check |

---

## 2. CON-04 Test Coverage Summary

| Coverage Group | Scope Covered | Test Case IDs | Verification Basis | Count & Status |
|---|---|---|---|---|
| **Automated Component & Integration (`medical-disclaimer.test.mjs`)** | Non-diagnostic copy, licensed professional advice, ARIA `role="note"` / `aria-label`, `inline`/`banner`/`print` variants, `showSpecialistLink`, `@media print` CSS rules, `PatientScreeningFlow` & `PatientDashboard` integration | `TC-CON-04-01` – `TC-CON-04-04` | Executed in `RET-144` (`test/RET-144-test-disclaimer-display`) + `lint`/`typegen`/`tsc`/`build` | **4 / 4 Pass** |
| **Manual UI Verification (`RET-143`)** | Visual layout & specialist link rendering on `/dashboard/patient` | `TC-CON-04-05` | Manually verified in browser during `RET-143` | **1 / 1 Pass** |
| **Manual E2E & Print Preview** | Live `/dashboard/patient/screening` `"result"` step & `Ctrl+P` / Save as PDF print output | `TC-CON-04-06` – `TC-CON-04-07` | Implemented & build-verified (`27/27` routes); live browser E2E/print check pending | **2 Pending Manual Check** |

*Table 1: CON-04 Medical Disclaimer Test Coverage Summary (RET-155 / TC-CON-04).*

---

## 3. CON-04 Test Case Matrix

| Test Case ID | Story / Backlog ID | Test Scenario / Title | Category | Preconditions & Test Input | Execution Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|---|
| `TC-CON-04-01` | `CON-04` / `RET-143` | Accessible non-diagnostic copy and licensed professional consultation advice | Positive / Accessibility | `MedicalDisclaimer` rendered with default props (`variant="banner"`, `showSpecialistLink=false`) | 1. Transpile `MedicalDisclaimer.tsx` via `ts.transpileModule`. 2. Render with `renderToStaticMarkup`. 3. Assert semantics and copy. | Renders `<aside role="note" aria-label="Medical disclaimer">`; includes *"Preliminary screening only — not a medical diagnosis"*, *"does not provide a medical diagnosis, prescription, or treatment dose"*, and *"consult a licensed healthcare professional"*; omits `/dashboard/patient/doctors` link. | `medical-disclaimer.test.mjs`: `renders accessible non-diagnostic copy and licensed professional advice` passed (`13.56ms`). | Pass |
| `TC-CON-04-02` | `CON-04` / `RET-143` | `inline`, `banner`, and `print` variants with optional specialist link and custom `className` | Positive / UI | `variant` in `["inline", "banner", "print"]`, `showSpecialistLink=true`, `className="custom-marker"` | 1. Render `MedicalDisclaimer` for each variant with `showSpecialistLink=true` and `className="custom-marker"`. 2. Inspect classes and anchor `href`. | Each variant applies `class="disclaimer <variant> custom-marker"` and renders `<a href="/dashboard/patient/doctors">` with *"Find a licensed eye specialist"*. | `medical-disclaimer.test.mjs`: `supports inline, banner, and print variants plus optional specialist link and className` passed (`2.88ms`). | Pass |
| `TC-CON-04-03` | `CON-04` / `RET-143` | `@media print` CSS rules keep disclaimer visible and unclipped in print/PDF exports | Positive / Print | `frontend/components/common/MedicalDisclaimer.module.css` | 1. Read `MedicalDisclaimer.module.css`. 2. Assert `@media print` block and required print declarations. | Contains `@media print` with `display: flex !important`, `visibility: visible !important`, `break-inside: avoid`, `page-break-inside: avoid`, and `print-color-adjust: exact`. | `medical-disclaimer.test.mjs`: `includes @media print rules to keep disclaimer visible and unclipped` passed (`1.99ms`). | Pass |
| `TC-CON-04-04` | `CON-04` / `RET-143` | Integration into `PatientScreeningFlow` (`"result"` step) and `PatientDashboard` | Integration | `PatientScreeningFlow.tsx` and `PatientDashboard.tsx` | 1. Inspect both component source files. 2. Assert import of `MedicalDisclaimer` and `<MedicalDisclaimer variant="banner" showSpecialistLink />` usage. | Both `PatientScreeningFlow.tsx` and `PatientDashboard.tsx` import `MedicalDisclaimer` from `@/components/common/MedicalDisclaimer` and render `<MedicalDisclaimer variant="banner" showSpecialistLink />`. | `medical-disclaimer.test.mjs`: `is integrated into PatientScreeningFlow result step and PatientDashboard` passed (`1.82ms`); `lint`, `typegen`, `tsc --noEmit`, and `27/27` `next build` passed. | Pass |
| `TC-CON-04-05` | `CON-04` / `RET-143` | Manual browser verification on `/dashboard/patient` | UI / Positive | Authenticated `dev_patient` (`dev-only-pass-123`) on `http://localhost:3000/dashboard/patient` | 1. Sign in as `dev_patient`. 2. Navigate to `/dashboard/patient`. 3. Inspect disclaimer banner and specialist link. | `MedicalDisclaimer` banner renders cleanly below the recent scan validations grid with *"Important notice"*, non-diagnostic text, and working *"Find a licensed eye specialist →"* link. | Visually verified on `/dashboard/patient` during `RET-143` (`Pass`). | Pass |
| `TC-CON-04-06` | `CON-04` / `RET-143` | Manual browser verification on `/dashboard/patient/screening` `"result"` step | UI / E2E | Authenticated `dev_patient`; backend + FastAPI AI validation service running | 1. Open `/dashboard/patient/screening`. 2. Accept consent and upload a valid eye image. 3. Inspect `"Quality comes first"` result step. | `MedicalDisclaimer` banner renders directly above the footer action bar alongside the modality/routing cards without blocking `"Replace image"` or `"Find a specialist →"`. | Static integration and `27/27` production build passed (`RET-143` / `RET-144`); live browser E2E step pending. | Pending Manual Check |
| `TC-CON-04-07` | `CON-04` / `RET-143` | Manual Print Preview (`Ctrl+P` / Save as PDF) preserves medical disclaimer | UI / Print | Browser on `/dashboard/patient` or `/dashboard/patient/screening` result view | 1. Press `Ctrl+P` (or Print → Save as PDF). 2. Inspect print preview pages. | Disclaimer box renders with high-contrast border/text (`#0f172a`), remains unclipped (`break-inside: avoid`), and omits interactive navigation link in print output. | `@media print` rules verified by `TC-CON-04-03`; live browser Print Preview check pending. | Pending Manual Check |

*Table 2: CON-04 Medical Disclaimer Test Case Matrix (RET-155 / TC-CON-04).*
