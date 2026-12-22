# SD-DISC-02: Doctor Profile View Sequence Diagrams (DISC-02 / RET-101)

- **Ticket**: `SD-DISC-02`
- **Parent story**: `DISC-02` (`RET-101`), Sprint 2
- **Related decisions**: `D-004` (cookie session and proxy), `D-016` (first-login password change)
- **Author**: Jawad Ahmad
- **Date / estimate**: 2026-12-22 / 2 hours
- **Base commit reviewed**: `8c9f11e`
- **Scope**: Documentation only. Read-only discovery and profile viewing from the Patient workspace.

**Story** ([Sprint 2 requirements](../../../../Sprints/report/Retara-Sprint2.docx), DISC-02): “As a patient, I want to view a detailed doctor profile so that I can decide whom to book.”

**Acceptance criteria:** The selected profile shows specialty, location, fee and availability. Figure 1 establishes which doctor was selected. Figure 2 covers all four fields, including missing values. Figure 3 covers unsuccessful requests and recovery. Task IDs below follow Jira.

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Patient / Viewer** | Actor | The Patient searches, selects a doctor and returns to results. Figure 3 uses Viewer because other roles can attempt to enter the workspace. |
| **Doctor search** | Next.js | `PatientDirectorySearch` renders `DoctorResultCard` links. The shared doctors layout hosts `DirectoryProvider`. |
| **Patient frontend** | Next.js | Dashboard cookie guard, `PatientShell`, `DoctorDetail` and `ProfileRequest`. Displays status, profile, schedule and navigation. |
| **API client** | Browser | `getMe`, `searchDoctors` and `getDoctorDetail` use `apiFetch` through the same-origin `/api` proxy. |
| **Django REST API** | Django REST Framework | `MeView` identifies the viewer. `DoctorListView` and `DoctorDetailView` share directory permissions and active filters. |
| **PostgreSQL DB** | Database | Supplies Doctor, Clinic, linked accounts and AvailabilitySlot rows through Django ORM queries. |

### Implementation facts preserved in these diagrams

- The Patient workspace checks the viewer's role. The directory API permits **any authenticated role** that passes `PasswordChangeCompleted`. Public fields exclude account identifiers, email and license number.
- A visible profile requires four active records: Doctor, linked user, Clinic and the Clinic Administrator's user account. Detail checks these again even if the card was visible earlier.
- **Scheduled availability does not guarantee bookability.** Confirm timing with the clinic. Consult a qualified eye-care professional for medical advice.

---

## 2. Figure 1 - Doctor discovery and navigation

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant S as Doctor search
    participant C as API client
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Web as Patient frontend

    P->>S: Open Doctors while signed in
    opt Apply filters
        P->>S: Enter q, name, city or specialty
        S->>S: Apply filters and reset to page 1
    end
    loop Initial search and each requested page
        S->>C: searchDoctors(filters, page)
        C->>API: GET /api/doctors/ with filters and page
        API->>API: Check session and password gate
        API->>DB: Filter active doctors and clinics<br/>and both active accounts
        DB-->>API: Count and page by ID, with stored windows
        API-->>C: 200 count, next, previous, results
        C-->>S: Public doctors and page metadata
        S-->>P: Result cards and page controls
        opt Another page requested
            P->>S: Choose Next or Previous
            S->>S: Update page, keep filters
        end
    end
    P->>S: View profile on selected card
    S->>Web: Open /dashboard/patient/doctors/{doctor.id}
    Note over S,Web: Shared layout retains tab, draft and applied filters, and page in memory
    Web-->>P: Selected profile (Figure 2)
    P->>Web: Back to doctor search
    Web->>S: Open /dashboard/patient/doctors
    S->>C: Repeat search with retained filters and page
    C->>API: GET /api/doctors/ with restored query
    API-->>C: 200 paginated results
    C-->>S: Refreshed page
    S-->>P: Show results with retained controls
```

**Figure 1:** DISC-01 supplies the selected Doctor ID. Returning through the shared layout restores search inputs and requests the page again. The results can change between requests.

The initial page is 1. Draft changes apply after 250 ms or on submit. The client trims and omits blank filters. `q` matches name, specialty, city or clinic name; individual filters narrow the results. Matching uses case-insensitive substrings. Pages contain up to 10 doctors in ascending ID order.

---

## 3. Figure 2 - Doctor profile retrieval

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant Web as Patient frontend
    participant C as API client
    participant API as Django REST API
    participant DB as PostgreSQL DB

    Web->>C: PatientShell calls getMe
    C->>API: GET /api/auth/me/
    API-->>C: 200 user
    C-->>Web: Patient, no password change due
    Web-->>P: Loading doctor profile.
    Web->>C: getDoctorDetail(doctorId, signal)
    C->>C: Validate positive safe integer ID
    C->>API: GET /api/doctors/{doctor_id}/<br/>Include cookies, no-store
    API->>API: Authenticate session, check IsAuthenticated<br/>and PasswordChangeCompleted
    API->>API: Capture server time for slot cutoff
    API->>DB: Find Doctor by ID with Clinic and user<br/>Require active Doctor, user, Clinic and admin account
    DB-->>API: Matching Doctor with Clinic and user
    API->>DB: Prefetch this doctor's AvailabilitySlot rows<br/>Start at or after cutoff, order by start then ID
    DB-->>API: Ordered windows or empty list
    API->>API: serialize_public_doctor(doctor)
    API-->>C: 200 OK with doctor object
    C->>C: Check matching ID and availability array
    C-->>Web: PublicDoctor
    Web-->>P: Name, specialty, clinic, city,<br/>consultation fee and experience
    opt Biography has nonblank text
        Web-->>P: About the doctor
    end
    alt Upcoming windows present
        Web->>Web: Format both boundaries in browser time zone
        Web-->>P: Local ranges, zone and booking disclaimer
    else Empty availability
        Web-->>P: No upcoming availability is scheduled.<br/>Contact the clinic for current hours.
    end
```

**Figure 2:** `GET /api/doctors/<doctor_id>/` returns the selected public profile. The cutoff includes a start exactly at `timezone.now()` and excludes past and already-started windows. An empty schedule is a successful `200` response.

| DISC-02 criterion | Response and display |
|---|---|
| Specialty | `specialty` under the doctor's name, or “Specialty not listed”. |
| Location | `clinic_name` under Clinic and the doctor's `city` under Location. Each falls back to “Not listed”. |
| Fee | `consultation_fee` and `fee` carry the same two-decimal string or `null`. The UI displays `consultation_fee`, including `0.00`, or “Not listed”. No currency is inferred. |
| Availability | `availability` contains slot `id`, `slot_start` and `slot_end`. `formatWindow` converts ISO timestamps with offsets using `Intl.DateTimeFormat("en-US")`, including overnight dates and nonzero seconds. The page names the browser zone. Invalid ranges show “Time unavailable”. |

---

## 4. Figure 3 - Alternative and error flows

```mermaid
sequenceDiagram
    autonumber
    actor P as Viewer
    participant Web as Patient frontend
    participant C as API client
    participant API as Django REST API

    P->>Web: Open profile route
    break No session cookie
        Web-->>P: Redirect to /login
    end
    Web->>C: Check workspace session
    C->>API: GET /api/auth/me/
    API-->>C: 200 user or 401 not_authenticated
    C-->>Web: Session result
    break Workspace access denied
        alt Session check failed
            Web-->>P: Redirect to /login?reason=expired
        else Password change due
            Web-->>P: Redirect to /change-password
        else Other non-Patient role
            Web-->>P: Redirect to role workspace
        end
    end
    Web-->>P: Loading doctor profile.
    Web->>C: Request selected valid ID
    C->>API: GET /api/doctors/{doctor_id}/
    break API access denied
        alt Missing or expired API session
            API-->>C: 401 not_authenticated
            C->>C: Redirect to /login?reason=expired
        else Gated account at API
            API-->>C: 403 password_change_required
            C->>C: Redirect to /change-password
        end
    end
    alt Unknown ID or any inactive link
        API-->>C: 404 doctor_profile_not_found
        C-->>Web: null
        Web-->>P: Doctor not found
    else Request failure
        alt Network failure
            C->>C: Fetch rejects
        else Server failure
            API-->>C: 5xx such as 503
        end
        C-->>Web: Rejected detail request
        Web-->>P: Load failure alert and Try again
        opt Patient retries and service recovers
            P->>Web: Try again
            Web-->>P: Loading doctor profile.
            Web->>C: Retry same ID with new signal
            C->>API: GET /api/doctors/{doctor_id}/
            API-->>C: 200 OK with doctor
            C-->>Web: Validated profile
            Web-->>P: Render profile and schedule
        end
    end
    opt Same layout retained
        P->>Web: Back to doctor search
        Web->>Web: Restore tab, filters and page
        Web-->>P: Show refreshed results as in Figure 1
    end
```

**Figure 3:** The dashboard guard, workspace check and detail request have separate failure paths. The `403` branch describes the shared API client's handling for a gated account. Under `D-016` only a Doctor, Clinic Administrator or Pharmacy User can require a first-login change. A Patient or Super Admin cannot trigger that gate.

### Error and alternative-path summary

| Condition | HTTP / UI result |
|---|---|
| Workspace check fails | `PatientShell` sends any unsuccessful `getMe` result to `/login?reason=expired`. A pending change is visible in a successful `me` response before the role check. |
| Detail `401` or `403` | `apiFetch` initiates the redirects shown above. The detail helper still rejects non-OK responses other than `404`. An ordinary `403 forbidden` has no password redirect and follows the error path. |
| Invalid route ID | A noncanonical, nonpositive or unsafe integer returns `null` locally without a detail GET. |
| Missing or hidden profile | Same `404 doctor_profile_not_found` for all four inactive cases and a missing record. The missing state offers back navigation without a retry button. |
| Invalid search page | Search interprets `404` as `invalidPage`. For page numbers above 1 the directory resets to page 1 and searches again. |
| Network error, server failure, mismatched response ID or non-array availability | The detail alert offers **Try again**. Each retry increments the attempt counter. Cleanup aborts the old request and ignores late results. |
| Back during loading | The back link sits outside `ProfileRequest`. Leaving the profile cancels the pending request. |

---

## 5. Implementation and test cross-check

- [S2-29 / RET-134](../../../../ai/worklog/2026-12-22-jawad-S2-29-doctor-detail-api.md) (`cedb36e`): [doctor API contract](../../../../api/doctors.md), [routes](../../../../../backend/accounts/urls.py), [directory views](../../../../../backend/accounts/views.py), [models](../../../../../backend/accounts/models.py), [public serializer](../../../../../backend/accounts/serializers.py) and [permissions](../../../../../backend/accounts/permissions.py).
- [S2-30 / RET-135](../../../../ai/worklog/2026-12-22-jawad-S2-30-doctor-profile-ui.md) (`64e5f5d`): [directory](../../../../../frontend/components/patient/PatientDirectorySearch.tsx), [context](../../../../../frontend/components/patient/DirectoryContext.tsx), [card](../../../../../frontend/components/patient/DoctorResultCard.tsx), [profile](../../../../../frontend/components/patient/DoctorDetail.tsx), [shell](../../../../../frontend/components/patient/PatientShell.tsx), [directory client](../../../../../frontend/lib/api/search.ts) and [session client](../../../../../frontend/lib/api/auth.ts).
- [S2-31 / RET-136](../../../../ai/worklog/2026-12-22-jawad-S2-31-doctor-profile-tests.md) (`8c9f11e`): [Django tests](../../../../../backend/accounts/tests.py), [client tests](../../../../../frontend/lib/api/search.test.mjs) and [schedule tests](../../../../../frontend/components/patient/schedule.test.mjs).

**Recorded S2-31 results:** Doctor detail API **9/9 passed** within focused Django **16/16 passed**; full Django regression **116/116 passed**; frontend **13/13 passed**. These are historical results. SD-DISC-02 checked sources and rendered diagrams only.

| Diagram claim | Implementation | Existing test evidence |
|---|---|---|
| Fig. 1: active results, filters and page selection | `DoctorListView`, `searchDoctors`, `DoctorResultCard` | `DoctorProfileApiTests.test_doctor_directory_returns_only_active_doctors_and_filters`, `test_filtered_second_page_links_to_selected_doctor`, `doctor and clinic searches send the applied filters and page without changing them` |
| Fig. 1: return to filtered page two | `DirectoryProvider`, `PatientDirectorySearch` | S2-30 browser/API checks and Jawad's recorded page-two confirmation |
| Fig. 2: selected profile, all four criteria and optional fields | `DoctorDetailView`, `serialize_public_doctor`, `Profile` | `test_patient_sees_only_selected_public_profile_and_upcoming_windows`, `test_biography_experience_and_unset_fee`, `detail uses the selected ID and a fresh authenticated GET` |
| Fig. 2: cutoff, ordering and local time | `AvailabilitySlot.Meta`, `formatWindow` | `test_empty_and_already_started_schedule`, `test_equal_start_times_are_ordered_by_slot_id`, `shows both boundaries in local time, respecting API offsets`, `shows both dates across midnight`, `local time can move both boundaries to the next day and retain seconds` |
| Fig. 3: session and password restrictions | `PasswordChangeCompleted`, `apiFetch` | `test_directory_access_rules`, `test_expired_session_cannot_read_detail`, `test_remaining_directory_roles_and_first_login_gate`, `detail handles 401 not_authenticated`, `detail handles 403 password_change_required`, `detail handles 403 forbidden` |
| Fig. 3: missing profile and recovery | `getDoctorDetail`, `ProfileRequest` | `test_missing_and_inactive_profiles_are_indistinguishable`, `invalid profile IDs never reach the API`, `404 means missing profile, while search reports an invalid page`, `server and network failures reject; a fresh request can recover` |

Unqualified `test_` methods belong to `DoctorDetailApiTests`. Node client tests mock fetch and navigation. S2-30 recorded a simulated `503` followed by a real API retry. S2-31 used mocked browser responses for display and connectivity checks.

---

## 6. Review notes and limitations

- **Jira dependency conflict:** S2-29 through S2-31 record that the dependency descriptions and linked relationships for `RET-134` (S2-29, detail API) and `RET-137` (S2-32, DOC-07 slot management) disagree about which work must precede the other. The records omit the exact link directions. Jawad approved reading existing DOC-01 windows independently of S2-32's add, edit and remove operations.
- The [ERD](../../../../Sprints/diagrams/RetaraERD.pdf) places reservation status on `APPOINTMENT`. The existing `AvailabilitySlot` model stores scheduled windows. Detail checks no appointment reservations and places no hold. Appointment creation, booking, payment and S2-32 slot management are outside these sequences.
- Search returns all stored windows and previews the first, which can be past. Detail evaluates the cutoff at request time. The in-memory directory context resets on reload or in a new tab.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-DISC-02-doctor-profile-sequence.md` (new)
- `docs/ai/worklog/2026-12-22-jawad-SD-DISC-02-doctor-profile-sequence.md` (new)
