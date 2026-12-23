# SD-PAT-02: Patient Health Information Sequence Diagram

- **Ticket**: `RET-172 / SD-PAT-02`
- **Related Story**: `PAT-02` (Patient health information — optional clinical fields & strict patient/doctor access control)
- **Author**: Muhammad Umar Zarar
- **Status**: Sprint 2 Design Deliverable (documentation only; extends `Patient` / `PatientMeProfileView` / `PatientProfilePage.tsx` from `PAT-01` / `S2-26`)

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Patient** | Actor | Authenticated `patient` user viewing or updating their optional health information (`diabetes_status`, `hypertension_status`, `allergies`, `current_medications`, `notes`) on `/dashboard/patient/profile`. |
| **Authorized Doctor** | Actor | Authenticated `doctor` user reviewing a patient's health information for clinical context. |
| **Next.js Web App** | Frontend (`:3000`) | Renders `PatientProfilePage` (`PatientShell`) or Doctor patient view (`DoctorShell`), ensures `csrftoken` (`GET /api/auth/csrf/`), and proxies `/api/*` with `credentials: "include"` and `X-CSRFToken`. |
| **Django REST API** | Backend (`:8000`) | Enforces `IsAuthenticated`, `PasswordChangeCompleted`, CSRF, strict RBAC (`IsPatient` for self-service; `IsDoctor` for doctor read), field validation, and `transaction.atomic()`. |
| **PostgreSQL DB** | Database (`:5432`) | Stores `patient` (`Patient`, `db_table = "patient"`) and optional nullable/blank health information columns linked 1:1 to `accounts_user`. |

---

## 2. Sequence Diagram — Patient Health Information (`PAT-02`)

![Figure 1: SD-PAT-02 Sequence Diagram — Patient Health Information Load, Update, and Authorized Doctor Access (PAT-02)](./SD-PAT-02-patient-health-info-sequence.png)

*Figure 1: SD-PAT-02 Sequence Diagram — Patient Health Information Load, Update, and Authorized Doctor Access (PAT-02).*

<details>
<summary>Mermaid source (SD-PAT-02)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor Pat as Patient
    actor Doc as Authorized Doctor
    participant Web as Next.js Web App
    participant API as Django REST API
    participant DB as PostgreSQL DB

    Note over Pat,DB: 1. Patient Loads Existing Optional Health Information
    Pat->>Web: Navigate to /dashboard/patient/profile
    Web->>API: GET /api/patients/me/profile/ (Session cookie)
    API->>API: Validate IsAuthenticated + PasswordChangeCompleted + IsPatient
    alt Unauthenticated or non-patient role
        API-->>Web: 401 not_authenticated / 403 forbidden
        Web-->>Pat: Redirect to /login or own workspace
    else Authorized Patient
        API->>DB: SELECT patient WHERE user_id = request.user.id
        DB-->>API: Return optional health fields (nullable/blank defaults if unset)
        API-->>Web: 200 OK (patient health info JSON)
        Web-->>Pat: Render profile & optional health information form
    end

    Note over Pat,DB: 2. Patient Saves / Updates Optional Health Information
    Pat->>Web: Edit optional fields (diabetes, hypertension, allergies, medications, notes) & Save
    Web->>API: GET /api/auth/csrf/ (if csrftoken missing)
    API-->>Web: 204 No Content (Set-Cookie csrftoken)
    Web->>API: PATCH /api/patients/me/profile/ (X-CSRFToken, partial payload)
    API->>API: Validate Session + CSRF + IsPatient (owner from request.user)
    alt Invalid field values, unlisted keys, or empty payload
        API-->>Web: 400 validation_error (field errors)
        Web-->>Pat: Show inline validation error (no DB changes)
    else Valid optional health info
        API->>DB: BEGIN transaction.atomic() -> select_for_update User -> update_or_create patient
        DB-->>API: Committed patient row
        API-->>Web: 200 OK (updated patient health info)
        Web-->>Pat: Display "Profile saved." banner & refreshed fields
    end

    Note over Doc,DB: 3. Authorized Doctor Views Patient Health Information
    Doc->>Web: Open patient health summary in Doctor Workspace
    Web->>API: GET /api/doctors/patients/{patient_id}/health-info/ (Session cookie)
    API->>API: Validate IsAuthenticated + PasswordChangeCompleted + RBAC
    alt Unauthenticated
        API-->>Web: 401 not_authenticated
        Web-->>Doc: Redirect to /login?reason=expired
    else Unauthorized user (other patient, clinic_admin, pharmacy_user)
        API-->>Web: 403 forbidden
        Web-->>Doc: Block access & show authorization error
    else Authorized Doctor
        API->>DB: SELECT patient & health info WHERE id = patient_id
        alt Patient record not found or not linked to doctor care
            DB-->>API: Not found
            API-->>Web: 404 not_found
            Web-->>Doc: Show safe not-found state
        else Patient health info found
            DB-->>API: Return health info (diabetes, hypertension, allergies, medications, notes)
            API-->>Web: 200 OK (patient health info JSON)
            Web-->>Doc: Render read-only patient health information
        end
    end
```

</details>

---

## 3. Step-by-Step Narrative Walkthrough

1. **Load Existing Optional Health Information**: Navigating to `/dashboard/patient/profile` (`PatientProfilePage`) triggers `GET /api/patients/me/profile/` (or `/api/patients/me/health-info/`). Django enforces `IsAuthenticated`, `PasswordChangeCompleted`, and `IsPatient`, resolving the owner strictly from `request.user` (`401` if unauthenticated, `403` for non-patient roles). Before first save, optional clinical fields return safe `null` / `""` defaults without creating a row.
2. **Save / Update Optional Health Information**: When the patient edits any subset of optional fields (e.g., diabetes status, hypertension/blood pressure, allergies, current medications, notes) and clicks **Save**, Next.js ensures a `csrftoken` cookie via `GET /api/auth/csrf/` and sends `PATCH` with `X-CSRFToken`. Django validates field lengths/choices and rejects unlisted or read-only keys (`400 validation_error`). Inside `transaction.atomic()`, Django locks `User` (`select_for_update(of=("self",))`) and executes `Patient.objects.update_or_create(...)`, returning `200 OK` with the updated profile.
3. **Authorized Doctor Access & Strict Isolation**: When a signed-in Doctor requests a patient's health information (`GET /api/doctors/patients/{patient_id}/health-info/`), Django enforces `IsAuthenticated`, `PasswordChangeCompleted`, and `IsDoctor` (plus care/clinic authorization). Any other patient, `clinic_admin`, `pharmacy_user`, or `super_admin` is rejected with `403 forbidden`, and missing/unlinked patient records return `404 not_found` without leaking clinical data.

---

## 4. Error & Alternative Paths

| Condition | HTTP Status | Error Code | Side Effects |
|---|---|---|---|
| Missing or expired `sessionid` | `401` | `not_authenticated` | None; redirects to `/login?reason=expired` |
| Missing/invalid `X-CSRFToken` or wrong role (`clinic_admin`, `pharmacy_user`, other `patient`) | `403` | `forbidden` | None |
| Pending first-login password change | `403` | `password_change_required` | Redirects to `/change-password` |
| Invalid field format, oversized text, empty payload, or unlisted key | `400` | `validation_error` | Full rollback; existing `patient` row unchanged |
| Unknown `patient_id` or inaccessible record on doctor view | `404` | `not_found` | None |

---

## 5. Alignment & Notes for Implementation

- **Already implemented (`PAT-01` / `S2-26`)**:
  - `Patient` (`backend/accounts/models.py`, `db_table = "patient"`) with `OneToOneField(User, on_delete=PROTECT, related_name="patient_profile")`, `date_of_birth`, `gender`, `phone`, and `city`.
  - `PatientMeProfileView` (`GET` / `PATCH` / `PUT /api/patients/me/profile/` in `backend/accounts/views.py`) using `IsAuthenticated, PasswordChangeCompleted, IsPatient`, `select_for_update`, and `update_or_create`.
  - `PatientProfilePage.tsx` (`frontend/components/patient/PatientProfilePage.tsx`) and `docs/api/patients.md`.
- **Proposed in Sprint 2 (`PAT-02`)**:
  - Add optional nullable/blank health information columns to `Patient` (or a linked health-info model) for diabetes status, hypertension/blood pressure, allergies, current medications, and clinical notes.
  - Add the doctor-scoped read endpoint (`GET /api/doctors/patients/<patient_id>/health-info/`) enforcing strict patient-owner and authorized-doctor-only access.
