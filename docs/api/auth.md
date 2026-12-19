# Retara Authentication API

Same-origin cookie session authentication proxied from Next.js (`/api/*` -> Django `/api/*`).
All mutating endpoints (`POST`) enforce Django CSRF protection (`X-CSRFToken` header matching the `csrftoken` cookie).
Clients must send `credentials: "include"` on every request.

The browser `Origin` must be listed in `CSRF_TRUSTED_ORIGINS`
(`http://localhost:3000` and `http://127.0.0.1:3000` by default), otherwise every
`POST` — login included — is rejected with `403 forbidden`.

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
    "full_name": "",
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
  "message": "Too many requests. Please wait a moment and try again."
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
        "full_name": "",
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

### 4b. Change Temporary Password (First Login — AUTH-11)
`POST /api/auth/change-password/`

Replaces a temporary initial password on first login for `clinic_admin`, `doctor`, and `pharmacy_user` accounts (`must_change_password = true`), clears `must_change_password`, clears `failed_login_attempts` / `locked_until`, writes an `AuditLog` (`password_changed`, `changes={"reason": "first_login"}`), and rotates the session key (`update_session_auth_hash`) so the active session stays signed in while older sessions are invalidated.

- **Auth**: Session cookie + CSRF required (`X-CSRFToken`)
- **Throttle**: `10/hour` per user (scope `auth_change_password`)
- **Request Body**:
```json
{
  "current_password": "Temp-Pass-123",
  "new_password": "My-Secure-EyeCare-99"
}
```
- **Password rules**: validated by Django `AUTH_PASSWORD_VALIDATORS` (minimum length from `settings.PASSWORD_MIN_LENGTH` = `12`, not a common password, not entirely numeric, not too similar to username or email), maximum length `128`, and must differ from `current_password` (no arbitrary composition rules).
- **Policy endpoint**: `GET /api/auth/password-policy/` (`AllowAny`, `allow_pending_password_change = True`) returns `200 {"min_length": 12}` from `settings.PASSWORD_MIN_LENGTH` so the UI never hard-codes the minimum length.
- **`200 OK`**:
```json
{
  "user": {
    "id": 6,
    "username": "doctor_pending",
    "email": "doctor.pending@retara.local",
    "full_name": "Dr. Pending Doctor",
    "role": "doctor",
    "must_change_password": false
  }
}
```
- **`400 Bad Request`** (wrong `current_password` or invalid `new_password`; flag stays `true`):
```json
{
  "code": "validation_error",
  "message": "This password is too short. It must contain at least 12 characters.",
  "errors": {
    "new_password": [
      "This password is too short. It must contain at least 12 characters."
    ]
  }
}
```
- **`401 Unauthorized`**: `not_authenticated`
- **`403 Forbidden`**: `password_change_not_required` (already changed, or role is `patient` / `super_admin`)
- **`429 Too Many Requests`**: `too_many_requests`

#### First-Login Gate & Allow-List
While `user.requires_password_change` is `true` (`must_change_password = true` and `role` in `clinic_admin`, `doctor`, `pharmacy_user`), `PasswordChangeCompleted` blocks every other authenticated endpoint with:
```json
{
  "code": "password_change_required",
  "message": "You must choose a new password before continuing."
}
```
Only four auth endpoints set `allow_pending_password_change = True`:
- `GET /api/auth/csrf/`
- `GET /api/auth/me/`
- `POST /api/auth/logout/`
- `POST /api/auth/change-password/`

*(Public `AllowAny` endpoints such as `login`, `register`, `verify-email`, `password-reset`, and `health` remain unaffected.)*

#### Cross-Ticket Contract Rules
- **ADM-01** (`POST /api/admin/accounts/`) and **CLN-02** (`POST /api/clinic/doctors/`) must create `clinic_admin`, `pharmacy_user`, and `doctor` accounts with `must_change_password = true`.
- **AUTH-01** (`POST /api/auth/register/`) leaves `must_change_password = false` for self-registered patients.
- **AUTH-03** (`POST /api/auth/password-reset/confirm/`) must set `must_change_password = false` when a user resets their password via email link.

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
- **Full name**: required, trimmed, max 150 characters; persisted as
  `User.full_name`, returned as `full_name` by sign-in and `GET /api/auth/me/`.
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

### 7. Request Password Reset
`POST /api/auth/password-reset/`

Emails a single-use reset link to `{FRONTEND_URL}/reset-password?token=…`.
Email matching is case-insensitive. Requesting a new link invalidates any older
unused reset token for the same account under a per-user database row lock so
concurrent requests leave only the newest usable link.

- **Auth**: Public + CSRF required (`X-CSRFToken`)
- **Throttle**: `5/hour` per IP (scope `auth_password_reset`)
- **Request Body**:
```json
{
  "email": "patient@retara.local"
}
```
- **`200 OK`** — the body is **identical for known and unknown addresses**, so
  the endpoint cannot be used to discover which emails are registered:
```json
{
  "code": "reset_requested",
  "message": "If an account exists for that email, a password reset link is on its way. Check your inbox — the link expires in 1 hour."
}
```
- **`400 Bad Request`**: `validation_error`.
- **`429 Too Many Requests`**: `too_many_requests`.
- The token lives in `EmailToken` with `purpose = "password_reset"` and expires
  in **1 hour** (per team leader instruction consistent with decision `D-014`,
  overriding the 24-hour expiry mentioned in the original Jira ticket; the
  24-hour registration email verification expiry is unchanged). In development
  the email prints to the terminal.

---

### 8. Confirm Password Reset
`POST /api/auth/password-reset/confirm/`

Atomically consumes the single-use `password_reset` token and stores the new
password. Verification tokens (`purpose = "verify"`) are rejected. Token
validation, consumption, and password updates execute inside a transaction that
locks the user row first and then the token row so concurrent confirmations
cannot both succeed.

On success, it also clears:
- `failed_login_attempts` (set to `0`) and `locked_until` (set to `null`), so a
  locked-out user can sign in immediately, and
- `must_change_password` (set to `false`), satisfying the `AUTH-11` cross-ticket
  rule so first-login users who reset via email are not forced to change their
  password again.

It does not alter the user's `role`, `is_email_verified`, or `is_active` status.
Failed confirmation attempts leave the password, `must_change_password`, and
lockout fields unchanged.

- **Auth**: Public + CSRF required (`X-CSRFToken`)
- **Throttle**: `5/hour` per IP (scope `auth_password_reset`)
- **Password rule**: at least 12 characters (`settings.PASSWORD_MIN_LENGTH`), containing a number and a symbol.
- **Request Body**:
```json
{
  "token": "…",
  "password": "New-Passw0rd!456"
}
```
- **`200 OK`**:
```json
{
  "code": "password_reset",
  "message": "Your password has been changed. You can now sign in."
}
```
- **`400 Bad Request`**: `invalid_token`, `token_used`, `expired_token`,
  `weak_password`, or `validation_error`.
- **`429 Too Many Requests`**: `too_many_requests`.

---

### 9. Role Workspaces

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
    ],
    "summary": [
      {
        "key": "screening",
        "label": "Screening",
        "value": null,
        "caption": "Your next eye check",
        "status": "planned"
      },
      {
        "key": "active_users",
        "label": "Active users",
        "value": "6",
        "caption": "Across all roles",
        "status": "live"
      }
    ]
  }
}
```
- **`summary`** holds the dashboard cards and is built on every request by
  `accounts.views.build_summary()`:
  - `status: "live"` — `value` is a real count queried from the database
    (e.g. Super Admin `active_users`).
  - `status: "planned"` — the backing table belongs to a ticket that has not
    landed yet (Clinic, Pharmacy, DoctorProfile, AuditLog, screening), so
    `value` is `null` and the UI renders "Coming soon" instead of a fake `0`.
- **`401 Unauthorized`**: no valid session.
- **`403 Forbidden`**: authenticated with a different role:
```json
{
  "code": "forbidden",
  "message": "You do not have permission to access this resource."
}
```

See `docs/sprint1/role_permission_matrix.md` for the full matrix, `docs/api/admin.md` for Super Admin organization account creation (`POST /api/admin/accounts/`), `docs/api/clinic.md` for Clinic Administrator doctor creation (`POST /api/clinic/doctors/`), and `docs/api/doctors.md` for Doctor profile & directory endpoints.
