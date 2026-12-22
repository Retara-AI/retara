# SD-CON-04: Medical Disclaimer on Results Sequence Diagram

- **Ticket**: `RET-154 / SD-CON-04`
- **Related Story**: `CON-04` (Medical disclaimer on screening results and reports)
- **Author**: Muhammad Umar Zarar
- **Status**: Sprint 2 Design Deliverable (documentation only; shared `MedicalDisclaimer` component and dedicated report page build on existing inline notices in `PatientScreeningFlow.tsx` and `PatientDashboard.tsx`)

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Patient** | Actor | Authenticated patient viewing a screening result (`/dashboard/patient/screening` or `/dashboard/patient`) or a screening report (`/dashboard/patient/reports/[id]`) and printing/exporting it. |
| **Next.js Web App** | Frontend (`:3000`) | Renders patient pages via `PatientShell`, invokes `apiFetch` (`credentials: "include"`), handles loading/empty/error states, and mounts the shared `MedicalDisclaimer` component. |
| **MedicalDisclaimer** | Shared UI Component | Reusable non-diagnostic notice component rendered alongside every screening result, report view, and `@media print` / export layout, stating the result is not a medical diagnosis and advising consultation with a licensed healthcare professional. |
| **Django REST API** | Backend (`:8000`) | Enforces `IsAuthenticated`, `PasswordChangeCompleted`, `IsPatient`, and user-scoped data access (`WHERE user_id = request.user.id`) for `/api/patient/screening/*`. |
| **PostgreSQL DB** | Database (`:5432`) | Stores `accounts_user`, `eye_scan`, and `routing_logs` records queried by Django for screening summaries, results, and reports. |

---

## 2. Sequence Diagram — Medical Disclaimer on Results & Reports (`CON-04`)

![Figure 1: SD-CON-04 Sequence Diagram — Medical Disclaimer on Screening Results and Reports (CON-04)](./SD-CON-04-medical-disclaimer-sequence.png)

*Figure 1: SD-CON-04 Sequence Diagram — Medical Disclaimer on Screening Results and Reports (CON-04).*

<details>
<summary>Mermaid source (SD-CON-04)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor Patient as Patient
    participant Web as Next.js Web App
    participant Disc as MedicalDisclaimer
    participant API as Django REST API
    participant DB as PostgreSQL DB

    Note over Patient,DB: Path A — Screening Result Page (/dashboard/patient/screening or /dashboard/patient)
    Patient->>Web: Navigate to screening result / dashboard page
    Web->>API: GET /api/patient/screening/summary/ (or POST /api/patient/screening/validate/)
    API->>API: Validate Session + PasswordChangeCompleted + IsPatient
    alt Unauthenticated or wrong role
        API-->>Web: 401 not_authenticated / 403 forbidden
        Web-->>Patient: Redirect to /login or own workspace
    else Authorized Patient
        API->>DB: SELECT eye_scan & routing_logs WHERE user_id = request.user.id
        alt No scans yet (empty state) or 503 service unavailable
            DB-->>API: Empty list / error
            API-->>Web: 200 empty summary or 503 error
            Web->>Disc: Mount non-diagnostic care notice
            Disc-->>Patient: Show empty/retry state + specialist link & disclaimer
        else Screening result available
            DB-->>API: Return scan & routing payload
            API-->>Web: 200 OK (screening result JSON)
            Web->>Disc: Render shared MedicalDisclaimer alongside result
            Disc-->>Patient: Display preliminary-screening notice (not a diagnosis, consult a licensed professional)
        end
    end

    Note over Patient,DB: Path B — Screening Report Page & Print / Export (/dashboard/patient/reports/[id])
    Patient->>Web: Open screening report page (/dashboard/patient/reports/[id])
    Web->>API: GET /api/patient/screening/reports/{id}/ (Session cookie)
    API->>API: Validate Session + IsPatient + ownership check
    alt Report not found or belongs to another user
        API-->>Web: 404 not_found / 403 forbidden
        Web-->>Patient: Show safe error state (no patient data leaked)
    else Report loaded
        API->>DB: SELECT scan, modality, quality & routing details
        DB-->>API: Return report record
        API-->>Web: 200 OK (report payload + disclaimer_required)
        Web->>Disc: Render MedicalDisclaimer in report header/footer
        Disc-->>Patient: Display report + non-diagnostic professional-care notice
        opt Patient triggers Print / Save as PDF
            Patient->>Web: Click "Print / Export PDF" (window.print())
            Web->>Disc: Ensure MedicalDisclaimer stays visible in @media print layout
            Disc-->>Patient: Print/PDF output includes full medical disclaimer
        end
    end
```

</details>

---

## 3. Step-by-Step Narrative Walkthrough

### Path A — Screening Result Page (`/dashboard/patient/screening` & `/dashboard/patient`)
1. **Navigation & API Request**: The patient navigates to `/dashboard/patient` (`PatientDashboard`) or completes an upload on `/dashboard/patient/screening` (`PatientScreeningFlow`). The Next.js frontend sends `GET /api/patient/screening/summary/` or `POST /api/patient/screening/validate/` via `apiFetch` (`credentials: "include"`).
2. **Auth & User Scoping**: Django enforces `IsAuthenticated`, `PasswordChangeCompleted`, and `IsPatient`, then queries `eye_scan` and `routing_logs` strictly scoped to `WHERE user_id = request.user.id`. Unauthenticated requests (`401`) redirect to `/login?reason=expired`.
3. **Result & Shared Disclaimer Rendering**:
   - **Result Available**: The frontend renders the screening result card alongside the shared `MedicalDisclaimer` component, which explicitly states that Retara provides preliminary screening only, **is not a medical diagnosis**, and advises the patient to **consult a licensed healthcare professional** (paired with a `"Find an eye specialist"` link to `/dashboard/patient/doctors`).
   - **Empty / Error State**: If the patient has no scans yet or `503 ai_service_unavailable` / network error occurs, the UI shows the empty or retry state while keeping non-diagnostic care guidance visible without fabricating clinical grades.

### Path B — Screening Report Page & Print/Export (`/dashboard/patient/reports/[id]`)
1. **Report Fetch & Ownership Check**: Opening `/dashboard/patient/reports/[id]` triggers `GET /api/patient/screening/reports/{id}/`. Django verifies `IsPatient` and confirms the requested scan/report belongs to `request.user`.
2. **Report & Disclaimer Composition**: On `200 OK`, Next.js renders the screening report and mounts `MedicalDisclaimer` prominently alongside the report summary so clinical context cannot be separated from the findings.
3. **Print / PDF Export Preservation**: When the patient triggers **Print / Export PDF** (`window.print()`), `@media print` styling ensures `MedicalDisclaimer` is never hidden, so any printed or exported report retains the full non-diagnostic and professional-consultation notice.

---

## 4. Error & Alternative Paths

| Condition | HTTP Status | Error Code | UI / Disclaimer Behavior |
|---|---|---|---|
| Missing or expired session | `401` | `not_authenticated` | `apiFetch` redirects to `/login?reason=expired` |
| Non-patient role or wrong owner | `403` | `forbidden` | Redirects to own role workspace or shows safe access error |
| Missing scan / report ID | `404` | `not_found` | Shows safe not-found state without exposing other users' data |
| AI service or network failure | `503` / `0` | `ai_service_unavailable` / `network_error` | Shows retry action; never fabricates screening grades |
| Empty scan history | `200` | `summary` (`total_scans: 0`) | Shows empty-state CTA to `/dashboard/patient/screening` + care notice |

---

## 5. Alignment & Notes for Implementation

- **Already implemented in codebase**:
  - `PatientDashboard` (`frontend/components/patient/PatientDashboard.tsx`) calls `GET /api/patient/screening/summary/` and renders an inline non-diagnostic care card (`"Retara does not provide a medical diagnosis—always consult a qualified eye care specialist for clinical assessment."`).
  - `PatientScreeningFlow` (`frontend/components/patient/PatientScreeningFlow.tsx`) calls `POST /api/patient/screening/validate/` and renders a `pendingNotice` (`"Modality acceptance is not a clinical grade or diagnosis..."`) on the result step.
  - `VerifyEmailStatus`, `AuthShell`, `PatientDirectorySearch`, and `WorkspaceShell` also display the platform-wide preliminary-screening disclaimer footer.
- **Proposed in Sprint 2 (`CON-04`)**:
  - Extract a single shared `MedicalDisclaimer` component (`frontend/components/common/MedicalDisclaimer.tsx` or `frontend/components/patient/MedicalDisclaimer.tsx`) so result views, the dedicated screening report page (`/dashboard/patient/reports/[id]`), and `@media print` exports render consistent, non-removable disclaimer text without duplication.
