# Retara Clinic Administrator API

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
All mutating endpoints (`POST`) enforce Django CSRF protection (`X-CSRFToken` header matching `csrftoken`).

---

## Create Doctor Account (`CLN-02` / `S1-17`)

`POST /api/clinic/doctors/`

Allows an authenticated `Clinic Administrator` (`clinic_admin`) to provision a `Doctor` (`doctor`) account inside an atomic transaction, create the linked `Doctor` (`doctor`) profile associated with the administrator's own `Clinic` (`clinic`), record an immutable `AuditLog` (`audit_log`) entry (`action = "account_created"`), generate a random temporary password satisfying the 12-character strength policy, set `must_change_password=True`, `is_active=True`, `is_email_verified=True`, and `created_by=<clinic_admin>`, and email initial credentials to the doctor's registered email address.

- Clinic ownership is always derived on the server from `Clinic.objects.filter(admin_user=request.user)`. Client-supplied `clinic_id` or `clinic` values targeting any other clinic are rejected with `403 forbidden`.
- The `Doctor` (`doctor`) role is always assigned on the server regardless of any client-supplied `role` value.
- If email delivery fails, the entire transaction rolls back so no orphaned `User`, `Doctor`, or `AuditLog` row is persisted. Plaintext temporary passwords are never returned in API responses or stored in `AuditLog.changes`.

- **Auth**: Session cookie + `X-CSRFToken` required; restricted to `clinic_admin` (`IsAuthenticated`, `IsClinicAdmin`).
- **Request Body**:
```json
{
  "email": "dr.ayesha@lahoreeye.local",
  "username": "dr_ayesha_malik",
  "full_name": "Dr. Ayesha Malik",
  "specialty": "Vitreoretinal Surgery",
  "city": "Lahore",
  "consultation_fee": "2500.00",
  "license_number": "PMDC-77889",
  "experience_years": 7,
  "bio": "Retina specialist."
}
```
  - `email` (required): trimmed and stored lowercase.
  - `username` (required): trimmed, validated with Django `UnicodeUsernameValidator`.
  - `full_name` (required): trimmed, persisted on both `User.full_name` and `Doctor.full_name`.
  - `specialty`, `city`, `consultation_fee` (or alias `fee`), `license_number`, `experience_years`, `bio` (all optional): validated with the same bounds as `PATCH /api/doctors/me/profile/` and persisted on the created `Doctor` profile.

### Responses

- **`201 Created`** (plaintext temporary password is emailed only and never returned in the API response):
```json
{
  "code": "account_created",
  "message": "Doctor account created and initial credentials emailed.",
  "user": {
    "id": 7,
    "username": "dr_ayesha_malik",
    "email": "dr.ayesha@lahoreeye.local",
    "full_name": "Dr. Ayesha Malik",
    "role": "doctor",
    "must_change_password": true
  },
  "doctor": {
    "id": 2,
    "user_id": 7,
    "username": "dr_ayesha_malik",
    "email": "dr.ayesha@lahoreeye.local",
    "full_name": "Dr. Ayesha Malik",
    "clinic_id": 1,
    "clinic_name": "Lahore Retina Centre",
    "specialty": "Vitreoretinal Surgery",
    "city": "Lahore",
    "consultation_fee": "2500.00",
    "fee": "2500.00",
    "license_number": "PMDC-77889",
    "experience_years": 7,
    "bio": "Retina specialist.",
    "availability": [],
    "is_active": true,
    "created_at": "2026-12-15T15:30:00+05:00",
    "updated_at": "2026-12-15T15:30:00+05:00"
  }
}
```
- **`400 Bad Request`**:
  - `validation_error` — missing/blank/malformed field values (`fields` included).
  - `email_taken` — an account with this email already exists (case-insensitive).
  - `username_taken` — an account with this username already exists.
  - `clinic_not_found` — the authenticated `clinic_admin` user has no linked `Clinic` record.
- **`401 Unauthorized`**: `not_authenticated` (no valid session).
- **`403 Forbidden`**: `forbidden` (non-`clinic_admin` role, missing/invalid CSRF token, inactive clinic, or mismatched client-supplied `clinic_id` / `clinic`).
- **`503 Service Unavailable`**: `email_delivery_failed` (initial credentials email could not be sent; transaction rolled back).
