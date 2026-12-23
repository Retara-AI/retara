# SD-DOC-07: Doctor Time Slots Sequence Diagram

- **Ticket**: `RET-158 / SD-DOC-07`
- **Related Story**: `DOC-07` (Doctor time slots — view, add, edit, and remove availability windows)
- **Author**: Muhammad Umar Zarar
- **Status**: Sprint 2 Design Deliverable (documentation only; grounded in `AvailabilitySlot`, `DoctorMeProfileView`, `DoctorProfileForm.tsx`, and `GET /api/doctors/<doctor_id>/` from `S2-29`)

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Doctor** | Actor | Authenticated `doctor` user managing their availability windows in the Doctor Workspace (`/doctor/profile`). |
| **Next.js Web App** | Frontend (`:3000`) | Renders `DoctorShell` and `DoctorProfileForm`, ensures `csrftoken` (`GET /api/auth/csrf/`), validates `slot_end > slot_start` on the client, and sends `GET`/`PATCH` requests with `credentials: "include"` and `X-CSRFToken`. |
| **Django REST API** | Backend (`:8000`) | Enforces `IsAuthenticated`, `PasswordChangeCompleted`, `IsDoctor`, CSRF, ownership (`_resolve_doctor_profile(request.user)`), `slot_end > slot_start`, and overlap checks inside `transaction.atomic()`. |
| **PostgreSQL DB** | Database (`:5432`) | Stores `doctor` (`Doctor`) and `availability_slot` (`AvailabilitySlot` with `CHECK (slot_end > slot_start)` and `(doctor_id, slot_start)` index). |

---

## 2. Sequence Diagram — Doctor Time Slots (`DOC-07`)

![Figure 1: SD-DOC-07 Sequence Diagram — Doctor Time Slots Load, Add, Edit, and Remove (DOC-07)](./SD-DOC-07-doctor-time-slots-sequence.png)

*Figure 1: SD-DOC-07 Sequence Diagram — Doctor Time Slots Load, Add, Edit, and Remove (DOC-07).*

<details>
<summary>Mermaid source (SD-DOC-07)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor Doc as Doctor
    participant Web as Next.js Web App
    participant API as Django REST API
    participant DB as PostgreSQL DB

    Note over Doc,DB: 1. Load Existing Time Slots
    Doc->>Web: Open Doctor Workspace availability page (/doctor/profile)
    Web->>API: GET /api/doctors/me/profile/ (Session cookie)
    API->>API: Validate IsAuthenticated + PasswordChangeCompleted + IsDoctor
    alt Unauthenticated or non-doctor role
        API-->>Web: 401 not_authenticated / 403 forbidden
        Web-->>Doc: Redirect to /login or own role workspace
    else Authorized Doctor
        API->>DB: SELECT doctor & availability_slot ORDER BY slot_start, id
        DB-->>API: Return Doctor + existing AvailabilitySlot rows
        API-->>Web: 200 OK (doctor.availability[])
        Web-->>Doc: Render existing time slots list
    end

    Note over Doc,DB: 2. Add a New Time Slot
    Doc->>Web: Enter slot_start & slot_end and click "+ Add availability slot"
    Web->>API: GET /api/auth/csrf/ (if csrftoken missing)
    API-->>Web: 204 No Content (Set-Cookie csrftoken)
    Web->>API: PATCH /api/doctors/me/profile/ (X-CSRFToken, availability[])
    API->>API: Check IsDoctor, resolve Doctor by request.user, validate range & overlaps
    alt Invalid time range or overlapping slot
        API-->>Web: 400 invalid_availability / overlapping_availability
        Web-->>Doc: Display inline validation error (no DB changes)
    else Valid non-overlapping slot
        API->>DB: BEGIN transaction.atomic() -> INSERT availability_slot
        DB-->>API: Committed new AvailabilitySlot row
        API-->>Web: 200 OK (updated doctor.availability[])
        Web-->>Doc: Re-hydrate slot list with saved slot
    end

    Note over Doc,DB: 3. Edit an Existing Time Slot
    Doc->>Web: Modify slot_start / slot_end for an existing slot & save
    Web->>API: PATCH /api/doctors/me/profile/ (or slot endpoint, X-CSRFToken)
    API->>API: Verify IsDoctor + slot ownership (doctor.user_id == request.user.id)
    alt Slot not found or owned by another doctor
        API-->>Web: 404 slot_not_found / 403 forbidden
        Web-->>Doc: Display safe error and keep current state
    else Invalid range or overlap with another slot
        API-->>Web: 400 invalid_availability / overlapping_availability
        Web-->>Doc: Show inline validation error
    else Valid update
        API->>DB: BEGIN transaction.atomic() -> UPDATE availability_slot
        DB-->>API: Committed updated AvailabilitySlot
        API-->>Web: 200 OK (updated doctor.availability[])
        Web-->>Doc: Refresh slot list with updated window
    end

    Note over Doc,DB: 4. Remove / Delete a Time Slot
    Doc->>Web: Click "Remove" on a slot & confirm
    Web->>API: PATCH /api/doctors/me/profile/ (remaining availability[], X-CSRFToken)
    API->>API: Verify IsDoctor + ownership check
    alt Slot missing or unauthorized
        API-->>Web: 404 slot_not_found / 403 forbidden
        Web-->>Doc: Show error message
    else Authorized removal
        API->>DB: BEGIN transaction.atomic() -> DELETE from availability_slot
        DB-->>API: Committed deletion
        API-->>Web: 200 OK (updated doctor.availability[])
        Web-->>Doc: Remove slot from UI list
    end
```

</details>

---

## 3. Step-by-Step Narrative Walkthrough

1. **Load Existing Time Slots**: Navigating to `/doctor/profile` triggers `getMyDoctorProfile()` (`GET /api/doctors/me/profile/`). Django enforces `IsAuthenticated`, `PasswordChangeCompleted`, and `IsDoctor`, resolves `Doctor` via `_resolve_doctor_profile(request.user)`, and returns `availability_slot` rows ordered by `slot_start, id`. Unauthenticated callers receive `401 not_authenticated` and non-doctor roles receive `403 forbidden`.
2. **Add a New Time Slot**: When the doctor enters `slot_start` and `slot_end` and submits, `apiFetch` ensures a `csrftoken` cookie via `GET /api/auth/csrf/` and sends `PATCH /api/doctors/me/profile/` with `X-CSRFToken`. `DoctorProfileUpdateSerializer` validates that `slot_end > slot_start` (`400 invalid_availability`) and that no two slots overlap (`400 overlapping_availability`). Inside `transaction.atomic()`, PostgreSQL persists the `AvailabilitySlot` row (enforcing `CHECK (slot_end > slot_start)`) and returns the refreshed `availability` array.
3. **Edit an Existing Time Slot**: Updating an existing slot's `slot_start`/`slot_end` executes the same `IsDoctor` + ownership check (`doctor.user_id == request.user.id`), rejecting missing or foreign slots (`404` / `403`) and invalid/overlapping ranges (`400`) before committing the update in PostgreSQL.
4. **Remove / Delete a Time Slot**: Clicking **Remove** (and confirming) sends the updated slot set (or slot deletion) with `X-CSRFToken`. After verifying `IsDoctor` and slot ownership, Django deletes the row inside `transaction.atomic()` and returns the updated schedule so the UI re-hydrates directly from PostgreSQL.

---

## 4. Error & Alternative Paths

| Condition | HTTP Status | Error Code | Side Effects |
|---|---|---|---|
| Missing or expired `sessionid` | `401` | `not_authenticated` | None; frontend redirects to `/login?reason=expired` |
| Non-doctor role, missing CSRF, or wrong owner | `403` | `forbidden` | None |
| Pending first-login password change | `403` | `password_change_required` | Redirects to `/change-password` |
| `slot_end <= slot_start` or invalid timestamp | `400` | `invalid_availability` | None; PostgreSQL `CHECK` also blocks invalid ranges |
| Overlapping time windows for the same doctor | `400` | `overlapping_availability` | None; existing slots unchanged |
| Unknown slot or missing doctor profile | `404` | `slot_not_found` / `doctor_profile_not_found` | None |

---

## 5. Alignment & Notes for Implementation

- **Already implemented in codebase**:
  - `AvailabilitySlot` (`backend/accounts/models.py`, `db_table = "availability_slot"`) with `doctor = ForeignKey(Doctor, on_delete=CASCADE)`, `slot_start`, `slot_end`, `CheckConstraint(slot_end__gt=slot_start)`, and `avail_doctor_start_idx`.
  - `DoctorMeProfileView` (`GET` / `PATCH` / `PUT /api/doctors/me/profile/` in `backend/accounts/views.py`) and `DoctorProfileUpdateSerializer` (`backend/accounts/serializers.py`) handle loading, adding, replacing/editing, and removing slots atomically.
  - `DoctorProfileForm.tsx` (`frontend/components/doctor/DoctorProfileForm.tsx`) persists add/remove actions immediately to PostgreSQL via `updateMyDoctorProfile(...)`.
  - `GET /api/doctors/<doctor_id>/` (`S2-29` / `DISC-02`) exposes upcoming stored `availability_slot` windows (`slot_start >= timezone.now()`) to patients.
- **Note on dedicated slot endpoints vs. profile `PATCH`**: Currently, add/edit/remove operations are persisted via `PATCH /api/doctors/me/profile/` (`availability` array replacement). If Sprint 2 introduces dedicated per-slot endpoints (`/api/doctors/me/slots/<id>/`), ownership (`403`/`404`) and overlap (`400`) checks follow the exact flow shown above.
