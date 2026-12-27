# Retara Doctor Profile & Directory API

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
All mutating endpoints (`PATCH` / `PUT`) enforce Django CSRF protection (`X-CSRFToken`).

---

## 1. Doctor Self-Profile (`DOC-01` / `S1-15`)

`GET /api/doctors/me/profile/`  
`PATCH /api/doctors/me/profile/`  
`PUT /api/doctors/me/profile/`

Allows an authenticated `doctor` user to view and update their profile (`full_name`, `specialty`, `city`, `consultation_fee` / `fee`, `license_number`, `experience_years`, `bio`) and manage their `AvailabilitySlot` (`availability_slot`) windows.

- **Auth**: Session cookie (+ `X-CSRFToken` on `PATCH`/`PUT`); restricted to `doctor` (`IsAuthenticated`, `IsDoctor`).
  - Unauthenticated → `401 not_authenticated`.
  - Any role other than `doctor` → `403 forbidden`.
  - Doctor user without a linked `Doctor` row (and not created by a Clinic Admin) → `404 doctor_profile_not_found`.

### `PATCH` Request Body (partial updates supported)

```json
{
  "full_name": "Dr. Sara M. Khan",
  "specialty": "Vitreoretinal Surgery",
  "city": "Lahore",
  "consultation_fee": "2500.00",
  "license_number": "PMDC-99881",
  "experience_years": 9,
  "bio": "Retina and diabetic eye care specialist.",
  "availability": [
    {
      "slot_start": "2026-12-20T09:00:00Z",
      "slot_end": "2026-12-20T09:30:00Z"
    }
  ]
}
```

- `fee` is accepted as an alias for `consultation_fee`.
- `availability` is optional: when provided, it replaces the doctor's `AvailabilitySlot` rows atomically after validating `slot_end > slot_start` and no overlapping windows; when omitted, existing slots remain unchanged.
- `clinic_id` and `user_id` cannot be modified by the doctor.

### `200 OK` Response

```json
{
  "doctor": {
    "id": 1,
    "user_id": 3,
    "username": "dev_doctor",
    "email": "doctor@retara.local",
    "full_name": "Dr. Sara M. Khan",
    "clinic_id": 1,
    "clinic_name": "Retara Dev Eye Clinic",
    "specialty": "Vitreoretinal Surgery",
    "city": "Lahore",
    "consultation_fee": "2500.00",
    "fee": "2500.00",
    "license_number": "PMDC-99881",
    "experience_years": 9,
    "bio": "Retina and diabetic eye care specialist.",
    "availability": [
      {
        "id": 1,
        "slot_start": "2026-12-20T09:00:00+00:00",
        "slot_end": "2026-12-20T09:30:00+00:00"
      }
    ],
    "is_active": true,
    "created_at": "2026-12-12T10:00:00+05:00",
    "updated_at": "2026-12-12T10:05:00+05:00"
  }
}
```

- **`400 Bad Request`**: `validation_error` (negative fee, out-of-range experience, oversized strings), `invalid_availability` (`slot_end <= slot_start`, past/current `slot_start`, or duration `< 45 minutes`), or `overlapping_availability`.

---

## 2. Active-Only Doctor & Clinic Search (`GET /api/doctors/`, `GET /api/clinics/`)

`GET /api/doctors/?q=&name=&city=&specialty=&page=1`

`GET /api/clinics/?q=&name=&city=&specialty=&page=1`

Returns a paginated list (`PAGE_SIZE = 10`) of **only active** doctors (`doctor.is_active=True`, `user.is_active=True`, `clinic.is_active=True`, `clinic.admin_user.is_active=True`) or clinics (`clinic.is_active=True`, `admin_user.is_active=True`), exposing only public ERD-backed directory fields.

- **Auth**: Session cookie required (`401 not_authenticated` when anonymous).
- **Query parameters**:
  - `q`: case-insensitive substring search (doctors: `full_name`, `specialty`, `city`, `clinic_name`; clinics: `name`, `city`, `address`, active doctors' `specialty`).
  - `name`: case-insensitive substring filter on `full_name` (doctors) or `name` (clinics).
  - `city`: case-insensitive substring filter on `city`.
  - `specialty`: case-insensitive substring filter on `specialty` (for clinics, matches via eligible active doctors without duplicate clinic rows).
  - `page`: 1-based page number (`404` on invalid or out-of-range page).

See [`docs/api/search.md`](search.md) for the complete `S1-20` / `S1-21` request/response specification, field types, and sample payloads.

---

## 3. Doctor detail (`DISC-02` / `S2-29`)

`GET /api/doctors/<doctor_id>/`

Use the integer `id` returned by doctor search. Any signed-in user who has completed
the required first-login password change can read this profile.

### Example: `GET /api/doctors/42/` — `200 OK`

```json
{
  "doctor": {
    "id": 42,
    "full_name": "Dr. Example",
    "clinic_id": 7,
    "clinic_name": "Example Eye Clinic",
    "specialty": "Retina",
    "city": "Lahore",
    "consultation_fee": "1250.50",
    "fee": "1250.50",
    "experience_years": 8,
    "bio": "",
    "availability": [
      {
        "id": 91,
        "slot_start": "2027-01-12T09:00:00+00:00",
        "slot_end": "2027-01-12T09:30:00+00:00"
      }
    ],
    "is_active": true
  }
}
```

| Field in `doctor` | Meaning |
| --- | --- |
| `id`, `full_name` | Public doctor profile ID and display name. |
| `clinic_id`, `clinic_name` | Linked clinic's ID and display name. |
| `specialty`, `city` | Specialty and practice city from the doctor profile. |
| `consultation_fee`, `fee` | Same two-decimal string in both fields, or `null` when unset. |
| `experience_years`, `bio` | Years of experience (integer or `null`) and profile text. |
| `availability` | Scheduled windows for this doctor, ordered by start time then ID. Each includes a slot `id` and ISO 8601 `slot_start` and `slot_end` timestamps with UTC offsets. |
| `is_active` | Always `true` for a visible profile. |

Detail includes windows starting at or after the server's current time when the request
is processed. Past and already-started windows are excluded. An empty schedule returns
`200` with `availability: []`. Search continues to list all stored windows.
**Scheduled windows do not guarantee booking.** This endpoint does not check reservations
or hold a slot. Confirm timing with the clinic.

### Errors

| HTTP status | `code` | When |
| --- | --- | --- |
| `401` | `not_authenticated` | Missing or expired session. |
| `403` | `password_change_required` | First-login password change is pending. |
| `404` | `doctor_profile_not_found` | Unknown profile ID, or inactive doctor, doctor account, clinic or Clinic Administrator account. |

All missing and inactive profiles return the same body:
`{"code":"doctor_profile_not_found","message":"Doctor profile not found."}`

---

## 4. Doctor Availability Slot Management (`DOC-07` / `S2-32`)

- `GET /api/doctors/me/slots/`
- `POST /api/doctors/me/slots/`
- `PATCH /api/doctors/me/slots/<slot_id>/`
- `PUT /api/doctors/me/slots/<slot_id>/`
- `DELETE /api/doctors/me/slots/<slot_id>/`

Allows an authenticated `doctor` user to list, add, edit, and remove individual `AvailabilitySlot` (`availability_slot`) windows without replacing their entire schedule on every mutation. Backward compatible with `DoctorMeProfileView` and `GET /api/doctors/<doctor_id>/`.

- **Auth**: Session cookie (+ `X-CSRFToken` on `POST`/`PATCH`/`PUT`/`DELETE`); restricted to `doctor` (`IsAuthenticated`, `PasswordChangeCompleted`, `IsDoctor`).
  - Unauthenticated → `401 not_authenticated`
  - Non-`doctor` role → `403 forbidden`
  - Pending first-login password change → `403 password_change_required`
  - Missing or foreign `slot_id` (owned by another doctor) → `404 slot_not_found`

### `GET /api/doctors/me/slots/` — `200 OK`

Returns all slots owned by the authenticated doctor ordered by `slot_start, id`:

```json
{
  "slots": [
    {
      "id": 12,
      "slot_start": "2027-01-15T09:00:00+00:00",
      "slot_end": "2027-01-15T09:45:00+00:00"
    }
  ]
}
```

### `POST /api/doctors/me/slots/` — `201 Created`

Request body:

```json
{
  "slot_start": "2027-01-15T10:00:00Z",
  "slot_end": "2027-01-15T10:45:00Z"
}
```

Response (`201 Created`):

```json
{
  "slot": {
    "id": 13,
    "slot_start": "2027-01-15T10:00:00+00:00",
    "slot_end": "2027-01-15T10:45:00+00:00"
  }
}
```

- Validates:
  - `slot_end > slot_start` (`400 invalid_availability`)
  - `slot_start > timezone.now()` — past or current start times are rejected (`400 invalid_availability`)
  - `slot_end - slot_start >= 45 minutes` — minimum 45-minute slot duration (`400 invalid_availability`)
  - No overlap with existing slots for the same doctor (`400 overlapping_availability`)

### `PATCH` / `PUT /api/doctors/me/slots/<slot_id>/` — `200 OK`

- `PATCH` supports partial updates (`slot_start` and/or `slot_end`); `PUT` requires both.
- Enforces `slot_end > slot_start`, `slot_start > timezone.now()`, minimum 45-minute duration (`400 invalid_availability`), and checks overlap against the doctor's other slots excluding `<slot_id>` (`400 overlapping_availability`).
- Returns `200 OK` with `{"slot": {"id": ..., "slot_start": "...", "slot_end": "..."}}`.

### `DELETE /api/doctors/me/slots/<slot_id>/` — `204 No Content`

- Deletes the slot if owned by the authenticated doctor and returns `204 No Content` (or `404 slot_not_found` if missing or owned by another doctor).

This directory helps users find care. Consult a qualified eye-care professional for medical advice.
