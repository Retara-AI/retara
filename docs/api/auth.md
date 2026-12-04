# Retara Authentication API

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
All mutating endpoints (`POST`) enforce Django CSRF protection (`X-CSRFToken` header matching the `csrftoken` cookie).
Clients must send `credentials: "include"` on every request.

---

## Endpoints

### 1. Issue CSRF Cookie
`GET /api/auth/csrf/`

Sets the `csrftoken` cookie so subsequent `POST` requests can pass `X-CSRFToken`.

- **Auth**: Public
- **Response**: `204 No Content` (no body)

---

### 2. Sign In
`POST /api/auth/login/`

Authenticates a user by exact `username` or case-insensitive `email`, enforces lockout after 5 consecutive wrong passwords (15 minutes), rotates the Django session key on success, and sets an `HttpOnly`, `SameSite=Lax` `sessionid` cookie with a 30-minute sliding inactivity timeout.

- **Auth**: Public + CSRF required (`X-CSRFToken`)
- **Throttle**: `20/min` per IP (`ScopedRateThrottle`, scope `auth_login`)
- **Request Body**:
```json
{
  "identifier": "dev_patient",
  "password": "dev-only-pass-123"
}
```

#### Responses
- **`200 OK`** (role is the role `code` from `accounts_role`):
```json
{
  "user": {
    "id": 5,
    "username": "dev_patient",
    "email": "patient@retara.local",
    "role": "patient",
    "must_change_password": false
  }
}
```
- **`401 Unauthorized`** (unknown identifier OR wrong password — identical body):
```json
{
  "code": "invalid_credentials",
  "message": "Invalid username, email, or password."
}
```
- **`403 Forbidden`** (patient account whose email has not been verified, correct password):
```json
{
  "code": "email_not_verified",
  "message": "Verify your email address before signing in. Check your inbox for the verification link."
}
```
- **`403 Forbidden`** (password matched, but `is_active` is `false`):
```json
{
  "code": "account_disabled",
  "message": "This account has been disabled. Contact your clinic administrator or support."
}
```
- **`403 Forbidden`** (missing or invalid `X-CSRFToken` / `csrftoken` cookie)
- **`423 Locked`** (5th failed attempt or existing `locked_until > now`):
```json
{
  "code": "account_locked",
  "message": "Too many failed sign-in attempts. Your account is temporarily locked.",
  "retry_after_seconds": 900
}
```
- **`429 Too Many Requests`** (IP rate limit exceeded):
```json
{
  "code": "too_many_requests",
  "message": "Too many sign-in attempts. Please wait a moment and try again."
}
```

---

### 3. Current Authenticated User
`GET /api/auth/me/`

Returns the currently authenticated user and refreshes the 30-minute sliding session expiry.

- **Auth**: Session cookie required
- **Responses**:
  - **`200 OK`**:
    ```json
    {
      "user": {
        "id": 5,
        "username": "dev_patient",
        "email": "patient@retara.local",
        "role": "patient",
        "must_change_password": false
      }
    }
    ```
  - **`401 Unauthorized`** (missing, invalid, or expired session):
    ```json
    {
      "code": "not_authenticated",
      "message": "Authentication credentials were not provided or have expired."
    }
    ```

---

### 4. Sign Out
`POST /api/auth/logout/`

Flushes the active Django session (idempotent: also returns `204` if already logged out or expired).

- **Auth**: CSRF required (`X-CSRFToken`)
- **Response**: `204 No Content`

---

### 5. Patient Sign-Up
`POST /api/auth/register/`

Creates a Patient account pending email verification, records consent, and emails a
single-use verification link. The account cannot sign in until the link is used.

- **Auth**: Public + CSRF required (`X-CSRFToken`)
- **Throttle**: `10/min` per IP (scope `auth_register`)
- **Request Body**:
```json
{
  "full_name": "Mehran Khan",
  "email": "mehran@example.com",
  "password": "Str0ng-Passw0rd!",
  "terms_accepted": true,
  "privacy_accepted": true
}
```
- **Password rule**: at least 12 characters, containing a number and a symbol.
- **`201 Created`**:
```json
{
  "code": "verification_sent",
  "message": "Account created. Check your email for the verification link.",
  "email": "mehran@example.com"
}
```
- **`400 Bad Request`**: `consent_required`, `email_taken`, `weak_password`, or `validation_error`.
- The verification email contains `{FRONTEND_URL}/verify-email?token=…` and expires in 24 hours.

---

### 6. Verify Email
`GET /api/auth/verify-email/?token=…`

Marks the patient's email as verified and activates the account. The token is single-use.

- **Auth**: Public
- **`200 OK`**:
```json
{
  "code": "email_verified",
  "message": "Your email is verified. You can now sign in."
}
```
- **`400 Bad Request`**: `invalid_token`, `token_used`, or `expired_token`.

---

### 7. Role Workspaces

Each role has one workspace endpoint guarded by a DRF permission class. The frontend renders
`/dashboard/patient`, `/dashboard/doctor`, `/dashboard/clinic-admin`, `/dashboard/pharmacy`,
and `/dashboard/super-admin` from these responses.

| Endpoint | Allowed role |
|---|---|
| `GET /api/workspaces/patient/` | Patient |
| `GET /api/workspaces/doctor/` | Doctor |
| `GET /api/workspaces/clinic-admin/` | Clinic Administrator |
| `GET /api/workspaces/pharmacy/` | Pharmacy User |
| `GET /api/workspaces/super-admin/` | Super Admin |

- **Auth**: Session cookie required
- **`200 OK`**:
```json
{
  "workspace": {
    "slug": "patient",
    "title": "Patient workspace",
    "role": "patient",
    "role_label": "Patient",
    "description": "Your eye-health home: screening, reports, doctors, appointments and pharmacy orders.",
    "navigation": [
      { "key": "dashboard", "label": "Dashboard" },
      { "key": "screening", "label": "Screening" }
    ]
  }
}
```
- **`401 Unauthorized`**: no valid session.
- **`403 Forbidden`**: authenticated with a different role:
```json
{
  "code": "forbidden",
  "message": "You do not have permission to access this resource."
}
```

See `docs/sprint1/role_permission_matrix.md` for the full matrix.
