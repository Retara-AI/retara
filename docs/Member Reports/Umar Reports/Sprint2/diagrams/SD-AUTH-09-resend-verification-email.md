# SD-AUTH-09: Resend Verification Email Sequence Diagram

- **Ticket**: `RET-150 / SD-AUTH-09`
- **Related Story**: `AUTH-09` (Resend verification email) — builds on `AUTH-01` (Patient sign-up & email verification)
- **Author**: Muhammad Umar Zarar
- **Status**: Sprint 2 Design Deliverable (documentation only; `POST /api/auth/verify-email/resend/` is proposed, not yet implemented)

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **User (Patient)** | Actor | Unverified patient requesting a fresh verification email from `/verify-email` and clicking old or new verification links. |
| **Next.js Web App** | Frontend (`:3000`) | Hosts `/verify-email` (`VerifyEmailStatus`), fetches `csrftoken` (`GET /api/auth/csrf/`) if absent, and proxies `/api/*` requests with `credentials: "include"` and `X-CSRFToken`. |
| **Django REST API** | Backend (`:8000`) | Enforces CSRF (`EnforceCsrfOnlyAuthentication`), input validation, rate limiting (`ScopedRateThrottle`), atomic token rotation (`transaction.atomic()`), email dispatch, and token verification (`GET /api/auth/verify-email/`). |
| **PostgreSQL DB** | Database (`:5432`) | Stores `accounts_user` (`User`) and `accounts_emailtoken` (`EmailToken` with `purpose="verify"`, `token`, `expires_at`, `used_at`). |
| **Email Service** | SMTP / Console Backend | Sends the new verification link (`{FRONTEND_URL}/verify-email?token=<new_token>`) via `django.core.mail.send_mail(..., fail_silently=False)`. |

---

## 2. Sequence Diagram — Resend Verification Email (`AUTH-09`)

![Figure 1: SD-AUTH-09 Sequence Diagram — Resend Verification Email (AUTH-09), Rate Limiting, Token Rotation, and Link Verification](./SD-AUTH-09-resend-verification-email.png)

*Figure 1: SD-AUTH-09 Sequence Diagram — Resend Verification Email (AUTH-09), Rate Limiting, Token Rotation, and Link Verification.*

<details>
<summary>Mermaid source (SD-AUTH-09)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor User as User (Patient)
    participant Web as Next.js Web App
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Mail as Email Service

    User->>Web: Click "Resend verification email" on /verify-email (enter email)
    Web->>API: GET /api/auth/csrf/ (if csrftoken missing)
    API-->>Web: 204 No Content (Set-Cookie csrftoken)
    Web->>API: POST /api/auth/verify-email/resend/ (X-CSRFToken, email)

    API->>API: Validate CSRF, normalize email & check ScopedRateThrottle
    alt Rate limit exceeded (threshold hit)
        API-->>Web: 429 Too Many Requests (too_many_requests, Retry-After)
        Web-->>User: Show wait / retry-after message
    else Invalid email format
        API-->>Web: 400 validation_error
        Web-->>User: Show inline validation error
    else Allowed & valid request
        API->>DB: SELECT accounts_user WHERE LOWER(email) = email
        alt Account not found or already verified
            API-->>Web: 200 OK (neutral verification_sent message)
            Web-->>User: Show generic inbox check message
        else Unverified user exists
            API->>DB: BEGIN transaction.atomic()
            API->>DB: Invalidate previous unused verify tokens (accounts_emailtoken)
            API->>API: Generate new token (secrets.token_urlsafe(32), TTL 24h)
            API->>DB: INSERT accounts_emailtoken (purpose="verify", expires_at=now+24h)
            API->>Mail: send_mail(verification_url with new_token, fail_silently=False)
            alt Email delivery fails
                Mail-->>API: SMTP / backend error
                API->>DB: ROLLBACK transaction (old token preserved, new discarded)
                API-->>Web: 503 email_delivery_failed
                Web-->>User: Show delivery failure, ask to retry later
            else Email delivered
                Mail-->>User: Deliver email with new verification link
                API->>DB: COMMIT transaction
                API-->>Web: 200 OK (code: "verification_sent")
                Web-->>User: Show confirmation to check inbox
            end
        end
    end

    Note over User,DB: Old Verification Link Clicked
    User->>Web: Open /verify-email?token=old_token
    Web->>API: GET /api/auth/verify-email/?token=old_token
    API->>DB: SELECT accounts_emailtoken WHERE token=old_token AND purpose="verify"
    DB-->>API: Not found / invalidated
    API-->>Web: 400 invalid_token (or expired_token)
    Web-->>User: Show invalid link error with "Resend verification email" option

    Note over User,DB: New Verification Link Clicked
    User->>Web: Open /verify-email?token=new_token
    Web->>API: GET /api/auth/verify-email/?token=new_token
    API->>DB: SELECT accounts_emailtoken WHERE token=new_token AND purpose="verify"
    DB-->>API: Valid token (used_at IS NULL, now < expires_at)
    API->>DB: BEGIN transaction.atomic()
    API->>DB: UPDATE accounts_emailtoken SET used_at = now
    API->>DB: UPDATE accounts_user SET is_email_verified = true, is_active = true
    API->>DB: COMMIT transaction
    API-->>Web: 200 OK (code: "email_verified")
    Web-->>User: Show success state & link to /login?verified=1
```

</details>

---

## 3. Step-by-Step Narrative Walkthrough

1. **User Action & CSRF Setup**: On `/verify-email` (`VerifyEmailStatus`), the user clicks **"Resend verification email"** and submits their email address. The Next.js frontend ensures a `csrftoken` cookie exists via `GET /api/auth/csrf/` and sends `POST /api/auth/verify-email/resend/` with `X-CSRFToken`.
2. **Validation & Rate Limiting**: Django validates the CSRF token, trims and lowercases `email`, and evaluates `ScopedRateThrottle` (proposed scope: `auth_resend_verification`, e.g., by IP/email). If the frequency threshold is exceeded, `retara_exception_handler` returns `429 Too Many Requests` (`code: "too_many_requests"`) with retry-after guidance (`Retry-After` header / wait time).
3. **Account-Enumeration Safety**: Django looks up `User` by `LOWER(email)`. If no account exists or `is_email_verified` is already `True`, it returns the same neutral `200 OK` response (`code: "verification_sent"`) without revealing whether the address is registered.
4. **Atomic Token Invalidation, Rotation & Email Dispatch**: For an unverified user, inside `transaction.atomic()`:
   - Any previously issued unused `EmailToken` rows (`purpose="verify"`, `used_at IS NULL`) for that user are invalidated (deleted or expired).
   - A fresh cryptographically random token (`secrets.token_urlsafe(32)`, 24-hour TTL via `EMAIL_VERIFICATION_TOKEN_TTL`) is inserted into `accounts_emailtoken`.
   - `send_mail(..., fail_silently=False)` sends the new link (`{FRONTEND_URL}/verify-email?token=<new_token>`).
   - If email delivery fails, the transaction rolls back so the new token is discarded and the user does not lose their previous valid state; the API returns `503 email_delivery_failed`.
5. **Old Link Rejected**: Clicking the superseded verification link calls `GET /api/auth/verify-email/?token=<old_token>`. Django finds no valid token and returns `400 invalid_token` (or `expired_token`), so the frontend renders the error panel with a retry/resend prompt.
6. **New Link Verified**: Clicking the latest verification link calls `GET /api/auth/verify-email/?token=<new_token>`. Inside `transaction.atomic()`, `VerifyEmailView` sets `token.used_at = timezone.now()`, `user.is_email_verified = True`, and `user.is_active = True`, returning `200 OK` (`code: "email_verified"`). The frontend displays the confirmation screen with a link to `/login?verified=1`.

---

## 4. Error & Alternative Paths

| Condition | HTTP Status | Error Code | Side Effects |
|---|---|---|---|
| Missing or invalid `X-CSRFToken` | `403` | `forbidden` | None |
| Malformed or missing `email` | `400` | `validation_error` | None |
| Resend threshold exceeded | `429` | `too_many_requests` | None; includes retry-after guidance (`Retry-After`) |
| Email not found or already verified | `200` | `verification_sent` | None (prevents account enumeration) |
| Email backend / SMTP failure | `503` | `email_delivery_failed` | Full DB rollback; old token preserved |
| Old / invalidated link clicked | `400` | `invalid_token` / `expired_token` | None; account remains unverified |
| Previously consumed link re-clicked | `400` | `token_used` | None; account is already verified |

---

## 5. Alignment & Notes for Implementation

- **Already implemented (Sprint 1)**:
  - `EmailToken` model (`backend/accounts/models.py`) with `Purpose.VERIFY`, `token = secrets.token_urlsafe(32)`, `EMAIL_VERIFICATION_TOKEN_TTL = timedelta(hours=24)`, `expires_at`, and `used_at`.
  - `GET /api/auth/verify-email/?token=...` (`VerifyEmailView` in `backend/accounts/views.py`) and `VerifyEmailStatus` (`frontend/components/auth/VerifyEmailStatus.tsx`).
  - `EnforceCsrfOnlyAuthentication`, `ScopedRateThrottle`, and `retara_exception_handler` (`429 too_many_requests` in `backend/accounts/exceptions.py`).
  - `send_mail(..., fail_silently=False)` with `EMAIL_BACKEND` (console in dev, SMTP in prod) and `FRONTEND_URL`.
- **Proposed in Sprint 2 (`AUTH-09`)**:
  - `POST /api/auth/verify-email/resend/` endpoint with dedicated throttle scope (e.g., `auth_resend_verification`) and `Retry-After` header / message surfaced on `429`.
  - `"Resend verification email"` button + email input state on `VerifyEmailStatus` (`frontend/components/auth/VerifyEmailStatus.tsx`).
- **Important codebase note (`token_used` handling)**: `VerifyEmailStatus.tsx` currently treats `code: "token_used"` as success (because Sprint 1 only sets `used_at` when setting `is_email_verified = True`). Therefore, when invalidating old tokens during resend, the backend should **delete** or **expire** (`expires_at = now`) previous unused `EmailToken` rows (or introduce a distinct revocation flag/code) rather than setting `used_at`, so clicking an old link reliably shows an invalid/expired error instead of a false success screen.
