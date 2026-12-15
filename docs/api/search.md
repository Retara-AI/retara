# Retara Doctor & Clinic Search API (`DISC-01` / `S1-20`)

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
Clients must send `credentials: "include"` on every request. Because both endpoints are read-only (`GET`), no `X-CSRFToken` header is required.

> **Clinical disclaimer**: Search results support eye-care provider discovery only and do not constitute medical advice, diagnosis, prescription, or dosage guidance.

---

## Common Rules

- **Authentication**: Session cookie required (`CookieSessionAuthentication`, `IsAuthenticated`).
  - Unauthenticated requests return **`401 Unauthorized`**:
    ```json
    {
      "code": "not_authenticated",
      "message": "Authentication credentials were not provided or have expired."
    }
    ```
  - Authenticated users of any Retara role (including `patient`) receive **`200 OK`**.
- **Matching**: All text filters (`q`, `name`, `city`, `specialty`) perform case-insensitive partial matching (`icontains`). Leading/trailing whitespace is trimmed; blank values are ignored.
- **Combined filters**: Multiple query parameters are combined with logical `AND`.
- **Ordering**: Deterministic ascending primary-key ordering (`id`).
- **Pagination**: DRF `PageNumberPagination` with fixed server-side `PAGE_SIZE = 10`.
  - Envelope:
    ```json
    {
      "count": 16,
      "next": "http://localhost:8000/api/doctors/?page=2",
      "previous": null,
      "results": []
    }
    ```
  - **Empty results** (no matching records on page 1 or unfiltered): returns **`200 OK`** with `count: 0`, `next: null`, `previous: null`, `results: []`.
  - **Invalid or out-of-range `page`** (e.g. `page=0`, `page=-1`, `page=abc`, or `page=99`): returns **`404 Not Found`**:
    ```json
    {
      "detail": "Invalid page."
    }
    ```

---

## 1. Search Doctors (`GET /api/doctors/`)

Returns a paginated list of **active, eligible doctors** only:
- `doctor.is_active = true`
- `doctor.user.is_active = true`
- `doctor.clinic.is_active = true`
- `doctor.clinic.admin_user.is_active = true`

### Query Parameters

| Parameter | Type | Description |
|---|---|---|
| `q` | string (optional) | Case-insensitive partial match across `full_name`, `specialty`, `city`, and `clinic_name`. |
| `name` | string (optional) | Case-insensitive partial match on `full_name`. |
| `city` | string (optional) | Case-insensitive partial match on `city`. |
| `specialty` | string (optional) | Case-insensitive partial match on `specialty`. |
| `page` | integer (optional, default `1`) | 1-based page number (`10` items per page). |

### Response Item Fields (`results[]`)

| Field | Type | Notes |
|---|---|---|
| `id` | integer | `Doctor.id` |
| `full_name` | string | Doctor's display name |
| `clinic_id` | integer | Linked `Clinic.id` |
| `clinic_name` | string | Linked `Clinic.name` |
| `specialty` | string | Medical specialty (e.g. `"Vitreoretinal Surgery"`) |
| `city` | string | Practice city |
| `consultation_fee` | string \| null | Decimal formatted to 2 decimal places (e.g. `"3000.00"`), or `null` |
| `fee` | string \| null | Alias of `consultation_fee` |
| `experience_years` | integer \| null | Years of experience, or `null` |
| `bio` | string | Public biography |
| `availability` | array\<object\> | Availability slots: `[{"id": int, "slot_start": ISO-8601, "slot_end": ISO-8601}]` |
| `is_active` | boolean | Always `true` in directory results |

Private fields (`user_id`, `username`, `email`, `password`, `license_number`, security/lockout fields) are never exposed.

### Sample Requests

```http
GET /api/doctors/?page=1
GET /api/doctors/?name=ayesha
GET /api/doctors/?city=lahore&specialty=glaucoma
GET /api/doctors/?q=clifton&page=1
```

### Sample `200 OK` Response

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "full_name": "Dr. Ayesha Raza",
      "clinic_id": 1,
      "clinic_name": "Lahore Vision Care Center",
      "specialty": "Vitreoretinal Surgery",
      "city": "Lahore",
      "consultation_fee": "3000.00",
      "fee": "3000.00",
      "experience_years": 12,
      "bio": "Vitreoretinal specialist focusing on diabetic retinopathy and macular disorders.",
      "availability": [],
      "is_active": true
    }
  ]
}
```

### Sample Empty-Result `200 OK` Response

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": []
}
```

---

## 2. Search Clinics (`GET /api/clinics/`)

Returns a paginated list of **active clinics** only:
- `clinic.is_active = true`
- `clinic.admin_user.is_active = true`

When filtering by `specialty` (or matching doctor specialties via `q`), only **eligible active doctors** (`doctor.is_active = true` and `doctor.user.is_active = true`) at that clinic are considered. Each matching clinic appears at most once even when multiple doctors at the clinic share or match the requested specialty.

### Query Parameters

| Parameter | Type | Description |
|---|---|---|
| `q` | string (optional) | Case-insensitive partial match across clinic `name`, `city`, `address`, or an eligible active doctor's `specialty`. |
| `name` | string (optional) | Case-insensitive partial match on `name`. |
| `city` | string (optional) | Case-insensitive partial match on `city`. |
| `specialty` | string (optional) | Case-insensitive partial match on `specialty` of at least one eligible active doctor in the clinic. |
| `page` | integer (optional, default `1`) | 1-based page number (`10` items per page). |

### Response Item Fields (`results[]`)

| Field | Type | Notes |
|---|---|---|
| `id` | integer | `Clinic.id` |
| `name` | string | Clinic name |
| `city` | string | Clinic city |
| `address` | string | Street address |
| `phone` | string | Public clinic phone |
| `contact_email` | string | Public clinic contact email |
| `description` | string | Public clinic description |
| `specialties` | array\<string\> | Sorted distinct non-empty specialties of eligible active doctors at this clinic |
| `doctor_count` | integer | Count of eligible active doctors at this clinic |
| `is_active` | boolean | Always `true` in directory results |

Private fields (`admin_user`, `admin_user_id`, `profile_completed_at`, `created_at`, `updated_at`, account credentials) are never exposed.

### Sample Requests

```http
GET /api/clinics/?page=1
GET /api/clinics/?name=vision
GET /api/clinics/?city=lahore
GET /api/clinics/?specialty=retina
GET /api/clinics/?name=clifton&city=karachi&specialty=retina
```

### Sample `200 OK` Response

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "name": "Lahore Vision Care Center",
      "city": "Lahore",
      "address": "42-B Jail Road, Shadman, Lahore",
      "phone": "+92-42-5550101",
      "contact_email": "contact@lahorevision.retara.local",
      "description": "Multi-specialty ophthalmology clinic offering retinal screening, glaucoma care, and anterior-segment consultations.",
      "specialties": [
        "Cataract & Refractive Surgery",
        "General Ophthalmology",
        "Glaucoma",
        "Vitreoretinal Surgery"
      ],
      "doctor_count": 4,
      "is_active": true
    }
  ]
}
```
