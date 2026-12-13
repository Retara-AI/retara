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

- **`400 Bad Request`**: `validation_error` (negative fee, out-of-range experience, oversized strings), `invalid_availability` (`slot_end <= slot_start`), or `overlapping_availability`.

---

## 2. Active-Only Doctor Directory (`GET /api/doctors/`)

`GET /api/doctors/?specialty=&city=&q=&page=1`

Returns a paginated list of **only active** doctors (`doctor.is_active=True`, `user.is_active=True`, `clinic.is_active=True`), hiding inactive doctors and exposing only public directory fields (no email/username/password).

- **Auth**: Session cookie required (`401 not_authenticated` when anonymous).
- **Query parameters**:
  - `specialty`: case-insensitive substring filter on `specialty`.
  - `city`: case-insensitive substring filter on `city`.
  - `q`: case-insensitive substring filter across `full_name`, `specialty`, `city`, and `clinic_name`.
