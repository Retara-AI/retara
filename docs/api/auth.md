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
