# SD-PAT-01: Patient Profile Sequence Diagrams (PAT-01 / RET-100)

- **Ticket**: `SD-PAT-01`
- **Parent story**: `PAT-01` (`RET-100`)
- **Related decisions**: `D-004` (sessions and CSRF), `D-011` (roles), `D-015` (account name), `D-016` (first-login restrictions)
- **Author**: Jawad Ahmad
- **Base commit reviewed**: `e84682c`
- **Scope**: Documentation of S2-26 (API), S2-27 (page) and S2-28 (regression coverage and date validation).

Opening **My profile** reads the account and any saved details. Only a valid save creates the linked `Patient` row. Figures 2 and 3 show the two sides of the same PATCH request.

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Patient** | Actor | Signs in, opens My profile, edits details and saves or cancels. |
| **Retara frontend** | Next.js | `PatientShell` checks access. `PatientProfilePage` keeps the saved profile and draft separate. `requestPatientProfile` uses `apiFetch` through the same-origin `/api` proxy. |
| **Django REST API** | Django REST Framework | Authenticates the session, checks permissions, validates fields and saves the account name and profile together. |
| **PostgreSQL DB** | Database | Stores the session, `accounts_user` and at most one `patient` row per user. |

### Implementation facts preserved in these diagrams

- `GET`, `PATCH` and `PUT` use `/api/patients/me/profile/`. The owner is `request.user`. Query parameters cannot select another user. The page saves with **PATCH**. The API's `put()` delegates to `patch()` with the same partial-update behavior.
- All three methods return `200` with a `patient` object on success. `full_name` comes from `User.full_name` (D-015). `age` is read-only: completed years on the server's local date (`Asia/Karachi`), or `null` without `date_of_birth`.
- A supplied name must contain 1–150 characters after trimming. A legacy blank name can remain omitted. City allows up to 80 characters. Gender accepts `female`, `male`, `other` or `undisclosed`. International phone numbers allow 7–15 digits within 30 trimmed characters, an optional leading `+`, spaces, hyphens and parentheses, and must end in a digit.
- Clear `gender`, `phone` or `city` with `""` and `date_of_birth` with `null`. Omitted fields keep their values.

---

## 2. Figure 1 — Open My profile

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant Web as Retara frontend
    participant API as Django REST API
    participant DB as PostgreSQL DB

    P->>Web: Sign in
    Web->>API: POST /api/auth/login/ with CSRF
    API-->>Web: 200 user and sessionid cookie
    P->>Web: Open /dashboard/patient/profile
    Web->>API: GET /api/auth/me/
    API-->>Web: 200 user, role and password-change flag
    Web->>Web: Allow Patient workspace and mount profile
    Web->>API: GET /api/patients/me/profile/ (no-store)
    API->>DB: Resolve session and User
    DB-->>API: Session user or no valid identity
    API->>API: Check authentication, password gate and Patient role
    alt Missing, invalid or expired session
        API-->>Web: 401 not_authenticated
        Web-->>P: Redirect to sign-in
    else Password change required for a gated role
        API-->>Web: 403 password_change_required
        Web-->>P: Redirect to /change-password
    else Other role
        API-->>Web: 403 forbidden
        Web-->>P: Show denial and Retry
    else Authorized Patient
        API->>DB: Find Patient linked to request.user
        alt No linked row
            DB-->>API: No match
            API->>API: Use unsaved Patient with empty details
            Note over API,DB: No Patient INSERT on GET
        else Profile exists
            DB-->>API: Birth date, gender, phone and city
        end
        API->>API: Include User.full_name and derive age or null
        API-->>Web: 200 patient
        Web-->>P: Display profile and read-only age
    end
```

**Figure 1:** Successful sign-in and page entry precede the independent API checks. On first read, birth date and age are `null`; gender, phone and city are empty strings. The page displays “Not specified” for missing values.

The shell normally redirects other roles to their workspace and accounts with a pending password change to `/change-password` before mounting the form. The API alternatives cover requests that reach Django. Under D-016, only Clinic Administrator, Doctor and Pharmacy User accounts can require a password change. Patients are exempt.

---

## 3. Figure 2 — Edit, cancel or submit changed fields

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant Web as Retara frontend
    participant API as Django REST API

    P->>Web: Edit profile
    Web->>Web: Start draft from saved profile
    P->>Web: Edit personal or contact details
    alt Cancel
        P->>Web: Cancel
        Web-->>P: Discard draft and show saved values
    else Save changes
        P->>Web: Save changes
        Web->>Web: Trim text, compare fields and validate edits
        alt Invalid input
            Web-->>P: Show field errors and keep draft
        else No changes
            Web-->>P: Close editor without a request
        else Valid changes
            Web->>Web: Disable controls while saving
            opt CSRF cookie missing or not yet fetched this session
                Web->>API: GET /api/auth/csrf/
                API-->>Web: 204 with csrftoken cookie
            end
            Web->>API: PATCH /api/patients/me/profile/<br/>Changed fields, sessionid and X-CSRFToken
            Note over Web,API: Figure 3 details this request
            alt Saved
                API-->>Web: 200 patient with server age
                Web->>Web: Replace profile, update header name and close editor
                Web-->>P: Show updated details and Profile saved.
            else Validation, ordinary denial or server error
                API-->>Web: 400, 403 forbidden or server error
                Web-->>P: Show error and keep draft editable
            else Connection lost
                Web-->>P: Show connection error and keep draft editable
            else Session expired or first-login gate applies
                API-->>Web: 401 or 403 password_change_required
                Web-->>P: Redirect to sign-in or password change
            end
        end
    end
```

**Figure 2:** The submit handler checks the name, date input, phone and city. Gender comes from a select list. A changed, nonempty birth date shows “Calculated when you save”. The client never sends `age`. Only a successful response replaces the saved values and supplies the header name.

---

## 4. Figure 3 — Validate and save the Patient's own profile

```mermaid
sequenceDiagram
    autonumber
    participant Web as Retara frontend
    participant API as Django REST API
    participant DB as PostgreSQL DB

    Web->>API: PATCH /api/patients/me/profile/
    API->>API: Authenticate session and enforce CSRF for writes
    alt No valid session
        API-->>Web: 401 not_authenticated
    else Missing or invalid CSRF
        API-->>Web: 403 forbidden
    else Pending password change on a gated account
        API-->>Web: 403 password_change_required
    else IsPatient fails
        API-->>Web: 403 forbidden
    else Authorized Patient
        API->>API: Validate partial input with PatientProfileSerializer
        alt Empty payload, protected key or invalid field
            API-->>Web: 400 validation_error with fields
        else Invalid date such as 2000-1-1 or future birth date
            API-->>Web: 400 validation_error for date_of_birth
        else Valid fields
            API->>DB: BEGIN and lock User by request.user.pk
            DB-->>API: Current account
            break Account no longer active or no longer a Patient
                API->>DB: ROLLBACK
                API-->>Web: 403 forbidden
            end
            opt full_name supplied
                API->>DB: UPDATE User.full_name
            end
            API->>DB: Look up Patient by locked User
            alt First save
                DB-->>API: No row
                API->>DB: INSERT linked Patient with supplied details
            else Later save
                DB-->>API: Existing Patient
                API->>DB: UPDATE supplied profile fields only
            end
            alt Persistence fails
                DB-->>API: Write error
                API->>DB: ROLLBACK name and profile changes
                API-->>Web: Server error
            else Writes succeed
                DB-->>API: Saved profile
                API->>API: Serialize name, details and derived age or null
                API->>DB: COMMIT
                API-->>Web: 200 patient
            end
        end
    end
```

**Figure 3:** `transaction.atomic()` encloses the owner lock, active Patient recheck, optional name update and `update_or_create(user=user, defaults=data)`. Even a name-only first save creates the linked row. The response data is prepared inside the transaction and returned after commit. The failure branch illustrates a profile write error after a name update.

---

## 5. Error and alternative-path summary

| Condition | HTTP / UI result | Effect |
|---|---|---|
| Cancel, unchanged form or client validation failure | No PATCH | Cancel and unchanged submissions close the editor. Invalid edits stay available for correction. |
| Missing, expired or invalid session | `401 not_authenticated` | `apiFetch` redirects to `/login?reason=expired`. |
| Pending first-login change | `403 password_change_required` | Password gate precedes role denial. The client redirects to `/change-password`. |
| Wrong role or failed write CSRF check | `403 forbidden` | No profile change. The page shows a denial if it remains open. |
| Invalid field, empty object, read-only `age`, protected `email`, ID, role or unknown key | `400 validation_error` | Entire write rejected. The form shows available field errors; an empty object yields `fields.non_field_errors`. |
| Non-null date lacks exact `YYYY-MM-DD` padding, is impossible or is in the future | `400 validation_error` | S2-28 rejects `2000-1-1` before date parsing. Today is valid. |
| Persistence exception | Server error | Rollback restores both records or leaves the first profile absent. The view defines no custom error body for this failure. |
| Network failure | Load: Retry. Save: editable draft and error. | A lost response alone cannot establish whether the server committed. Draft state is local to the mounted page. |

---

## 6. Implementation and test cross-check

The Sprint 2 PAT-01 criteria are “Profile can be added and edited” and “Input is validated and saved correctly”. The following evidence covers both criteria. Backend test names refer to `backend/accounts/test_patient_profile.py`.

| Diagram claim | Implementation source | Existing evidence |
|---|---|---|
| Initial read, one-to-one link and age | `backend/accounts/models.py` (`Patient`), `views.py` (`PatientMeProfileView.get`) | `test_initial_read_does_not_create_row`, `test_unique_link_and_role`, `test_birth_today_and_leap_day_age_on_later_reads` |
| Session ownership, CSRF and access order | `backend/accounts/authentication.py`, `permissions.py`, `views.py` | `test_owner_is_session_user_and_account_fields_are_protected`, `test_anonymous_and_other_roles_denied`, `test_csrf_required_for_writes`, `test_pending_password_change_precedes_role_denial` |
| First save, account name, partial PATCH and PUT | `PatientMeProfileView.patch` and `.put`, `PatientProfileSerializer` | `test_create_edit_and_clear`, `test_legacy_first_save_and_name_only_edit_use_account_name`, `test_patch_preserves_omitted_fields_and_clears_optional_text` |
| Date, phone and other input checks | `backend/accounts/serializers.py`, `Patient` validators | `test_birth_date_requires_yyyy_mm_dd`, `test_maximum_lengths_and_international_phone_boundaries`, `test_invalid_input_never_writes`, `test_invalid_edits_preserve_existing_profile_and_account` |
| Atomic rollback | `PatientMeProfileView.patch` | `test_profile_failure_rolls_back_name`, `test_failure_after_both_updates_rolls_back_existing_records` |
| Changed fields, CSRF, response and retry | `frontend/components/patient/profileForm.ts`, `frontend/lib/api/{auth,patients}.ts` | `profileForm.test.mjs`, `patients.test.mjs` |
| Cancel, header, success and draft retention | `frontend/components/patient/{PatientShell,PatientProfilePage}.tsx` | S2-27 and S2-28 worklogs, including the mocked 400 and retry in S2-28 |

## 7. Review notes and limitations

- The original `RetaraERD.pdf` lists `PATIENT.full_name`. D-015, `docs/database/retara.dbml` and the implementation place the name on `User`. The shell falls back to `username` for a blank account name.
- The Sprint 2 report uses older task numbers. These figures follow S2-26 through S2-28 and the contracts in `docs/api/patients.md` and `docs/api/auth.md`.
- The rollback tests assert exceptions and database state. They do not establish a specific HTTP error payload.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-PAT-01-patient-profile-sequence.md`
- `docs/ai/worklog/2026-12-22-jawad-SD-PAT-01-patient-profile-sequence.md`
