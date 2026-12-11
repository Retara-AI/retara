# Retara Super Admin API

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
All mutating endpoints (`POST`) enforce Django CSRF protection (`X-CSRFToken` matching `csrftoken`).

---

## Create Clinic or Pharmacy Account (`ADM-01` / `S1-12`)

`POST /api/admin/accounts/`

Creates a `Clinic Administrator` (`clinic_admin`) or `Pharmacy User` (`pharmacy_user`) account inside an atomic transaction, creates the linked `Clinic` (`clinic`) or `Pharmacy` (`pharmacy`) record, records an immutable `AuditLog` (`audit_log`) entry (`action = "account_created"`), generates a random temporary password satisfying the 12-character strength policy, sets `must_change_password=True` and `created_by=<super_admin>`, and emails initial credentials to the registered address.

If email delivery fails, the entire transaction rolls back so no orphaned `User`, `Clinic`, `Pharmacy`, or `AuditLog` row is persisted. Plaintext passwords are never stored in `AuditLog.changes`.

- **Auth**: Session cookie + `X-CSRFToken` required; restricted to `super_admin` (`IsAuthenticated`, `IsSuperAdmin`).
- **Request Body**:
```json
{
  "email": "admin@lahoreeye.local",
  "username": "lahore_eye_clinic",
  "role": "clinic_admin",
  "full_name": "Dr. Tariq Mahmood",
  "name": "Lahore Eye Clinic"
}
```
  - `email` (required): trimmed and stored lowercase.
  - `username` (required): trimmed, validated with Django `UnicodeUsernameValidator`.
  - `role` (required): must be `"clinic_admin"` or `"pharmacy_user"`.
  - `full_name` (optional, default `""`): persisted on `User.full_name`.
  - `name` (optional, default `""`): persisted on `Clinic.name` or `Pharmacy.name`.

### Responses

- **`201 Created`** (plaintext temporary password is emailed only and never returned in the API response):
```json
{
  "code": "account_created",
  "message": "Account created and initial credentials emailed.",
  "user": {
    "id": 6,
    "username": "lahore_eye_clinic",
    "email": "admin@lahoreeye.local",
    "full_name": "Dr. Tariq Mahmood",
    "role": "clinic_admin",
    "must_change_password": true
  },
  "organization": {
    "type": "clinic",
    "id": 1,
    "name": "Lahore Eye Clinic",
    "is_active": true
  }
}
```
- **`400 Bad Request`**:
  - `validation_error` — missing/blank/malformed field values (`fields` included).
  - `invalid_role` — `role` is not `"clinic_admin"` or `"pharmacy_user"`.
  - `email_taken` — an account with this email already exists (case-insensitive).
  - `username_taken` — an account with this username already exists.
- **`401 Unauthorized`**: `not_authenticated` (no valid session).
- **`403 Forbidden`**: `forbidden` (authenticated with any role other than `super_admin`, or missing/invalid CSRF token).
- **`503 Service Unavailable`**: `email_delivery_failed` (initial credentials email could not be sent; transaction rolled back).
