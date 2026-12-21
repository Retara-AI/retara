# SD-AUTH-03: Password Reset Sequence Diagrams (AUTH-03 / RET-99)

- **Ticket**: `SD-AUTH-03`
- **Parent story**: `AUTH-03` (`RET-99`)
- **Related decisions**: `D-014` (password reset endpoint, throttle, 1-hour expiry), `D-016` (`AUTH-11` forced password change)
- **Author**: Jawad Ahmad
- **Base commit reviewed**: `2e53e6c`
- **Scope**: Documentation only. No backend/frontend production code, tests, migrations, database records, Docker configuration, or environment files were changed.

This document describes the **implemented** Retara password-reset flow as of the base commit. No real passwords, reset tokens, patient data, or personal identifiers are included. Token and password values are shown only as placeholders.

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Registered user** | Actor | Requests a reset link, opens the emailed link, chooses a new password, and signs in again. The same form is also used when the submitted address is not registered; the response is deliberately identical. |
| **Retara frontend** | Next.js App Router (`:3000`) | Renders `/forgot-password`, `/reset-password`, and `/login`; validates input; fetches the CSRF cookie and password policy; calls Django through the same-origin `/api/*` proxy; maps `400`, `403`, `429`, and network failures to user-facing messages. Business rules are not implemented here. |
| **Django REST API** | Backend (`:8000`) | Enforces CSRF and `auth_password_reset` throttling, normalizes input, issues and consumes single-use `EmailToken` rows, updates password hashes and login state, and returns generic non-enumerating responses. |
| **PostgreSQL DB** | Database (`:5432`) | Stores `accounts_user`, `accounts_emailtoken`, and Django session rows. Reset issuance deletes prior unused reset tokens; confirmation locks the user row before the token row and writes token consumption plus password/flag updates in one transaction. |
| **Email delivery service** | SMTP / console backend | Delivers the one-time reset URL `{FRONTEND_URL}/reset-password?token=...`. Development uses Django's console email backend by default. |

### Implementation facts preserved in this diagram

- Password-reset tokens use `purpose = "password_reset"` and expire in **1 hour** (`PASSWORD_RESET_TOKEN_TTL`).
- Registration email-verification tokens continue to use **24 hours** (`EMAIL_VERIFICATION_TOKEN_TTL`); that TTL is unchanged and is not part of this reset flow.
- Both reset endpoints are public but require a valid Django CSRF cookie/header and share the `auth_password_reset` scope: **5 requests/hour per IP**.
- A new reset request deletes earlier **unused** password-reset tokens for that user under a database row lock. A superseded token therefore returns `invalid_token`.
- `verify` tokens cannot be used to reset a password; they are rejected as `invalid_token`.
- Confirmation validates the payload and password policy before token lookup, then checks used/expired state inside a transaction.
- Success sets `must_change_password = false` (`AUTH-11`), resets `failed_login_attempts` and `locked_until`, changes the password hash, and consumes the token.
- Django's `set_password()` changes the session auth hash, so previously authenticated sessions fail later `GET /api/auth/me/` calls with `401 not_authenticated`. Session rows are not explicitly deleted by this endpoint.
- The reset does not change `role`, `is_active`, or `is_email_verified`.

> **Rendering note:** The repository's earlier D-03 diagram includes rendered PNGs produced with `@mermaid-js/mermaid-cli`. That CLI/package is not installed in this checkout, and no dependency was installed for this documentation-only ticket. The Mermaid sources below are renderable by GitHub/GitLab and Mermaid-aware Markdown viewers; no PNG is committed here.

---

## 2. Figure 1 — Request a password-reset link

```mermaid
sequenceDiagram
    autonumber
    actor U as Registered user
    participant Web as Retara frontend
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Mail as Email delivery service

    U->>Web: Navigate to /forgot-password
    Web->>Web: Render email form
    U->>Web: Submit email address
    Web->>Web: Trim email, validate format, disable repeat submit

    opt csrftoken cookie missing
        Web->>API: GET /api/auth/csrf/
        API-->>Web: 204 No Content (Set-Cookie: csrftoken)
    end

    Web->>API: POST /api/auth/password-reset/ (email, X-CSRFToken)

    alt Transport/network failure
        Web--xAPI: Request fails before response
        Web-->>U: Show connection issue (retryable)
    else CSRF invalid
        API-->>Web: 403 forbidden
        Web-->>U: Show request failure
    else Throttle limit exceeded (5/hour per IP)
        API-->>Web: 429 too_many_requests
        Web-->>U: Show Too many attempts
    else Malformed email
        API-->>Web: 400 validation_error
        Web-->>U: Show inline email error
    else Valid email
        API->>API: Trim and lowercase email
        API->>DB: Look up User by email__iexact
        alt Email is registered
            API->>DB: Lock User row (SELECT FOR UPDATE)
            API->>DB: Delete prior unused password_reset tokens
            API->>API: Generate single-use token, expires_at = now + 1 hour
            API->>DB: INSERT EmailToken (purpose=password_reset, used_at=NULL)
            API->>Mail: send_mail reset URL with token
            alt Email delivery fails
                Mail-->>API: Delivery error
                API-->>Web: 5xx server error
                Web-->>U: Show generic retry message
            else Email delivered
                Mail-->>U: Deliver one-hour reset link
                API-->>Web: 200 reset_requested (generic message)
                Web-->>U: Show Check your email (no account-existence claim)
            end
        else Email is not registered
            API->>API: Do not issue token or send email
            API-->>Web: Same 200 reset_requested message
            Web-->>U: Same Check your email message
        end
    end
```

**Figure 1:** Forgot-password request, token issuance, and generic registered/unregistered handling. Registration verification is a separate 24-hour flow and is intentionally absent here.

---

## 3. Figure 2 — Open the link, confirm the reset, and sign in

```mermaid
sequenceDiagram
    autonumber
    actor U as Registered user
    participant Web as Retara frontend
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Mail as Email delivery service

    Note over Mail,U: The emailed /reset-password link contains the token and expires after 1 hour.

    U->>Web: Open emailed reset link
    Web->>API: GET /api/auth/password-policy/
    API-->>Web: 200 min_length (default 12)
    Web->>Web: Read token from query string

    alt Token missing
        Web-->>U: Show invalid-link banner and Request a new link
    else Token present
        Web->>Web: Render new/confirm fields and policy checklist
        U->>Web: Enter new password and confirmation

        alt Client validation fails (empty, short, no number/symbol, mismatch)
            Web-->>U: Inline field errors, no confirmation request
        else Client validation passes
            opt csrftoken cookie missing
                Web->>API: GET /api/auth/csrf/
                API-->>Web: 204 No Content (Set-Cookie: csrftoken)
            end

            Web->>API: POST /api/auth/password-reset/confirm/ (token, new password, X-CSRFToken)

            alt Transport/network failure
                Web--xAPI: Request fails before response
                Web-->>U: Show connection issue (retryable)
            else CSRF invalid
                API-->>Web: 403 forbidden
                Web-->>U: Show request failure
            else Throttle limit exceeded (5/hour per IP)
                API-->>Web: 429 too_many_requests
                Web-->>U: Show Too many attempts
            else Missing/malformed token or password
                API-->>Web: 400 validation_error, token not consumed
                Web-->>U: Show inline/generic validation error
            else Weak password (under 12 chars or missing number/symbol)
                API-->>Web: 400 weak_password, token not consumed
                Web-->>U: Show password policy error
            else Token lookup fails (unknown, verification purpose, or superseded)
                API->>DB: SELECT EmailToken WHERE token AND purpose=password_reset
                DB-->>API: No usable row
                API-->>Web: 400 invalid_token
                Web-->>U: Show invalid-link banner and Request a new link
            else Token exists
                API->>DB: BEGIN, lock User row then EmailToken row
                alt Token already consumed
                    API-->>Web: 400 token_used
                    Web-->>U: Show already-used banner and Request a new link
                else Token expired (now >= expires_at)
                    API-->>Web: 400 expired_token
                    Web-->>U: Show expired banner and Request a new link
                else Valid unused token
                    API->>DB: UPDATE EmailToken.used_at = now
                    API->>DB: UPDATE User.password hash, must_change_password=false, failed_login_attempts=0, locked_until=NULL
                    API->>DB: COMMIT
                    Note over API,DB: set_password() changes the auth hash, existing session cookies no longer authenticate
                    API-->>Web: 200 password_reset
                    Web-->>U: Show Password changed and Continue to sign in

                    opt Existing session tries /api/auth/me/
                        Web->>API: GET /api/auth/me/ (old sessionid)
                        API->>DB: Compare stored session auth hash
                        API-->>Web: 401 not_authenticated
                        Web-->>U: Redirect to sign-in
                    end

                    U->>Web: Submit old password at /login
                    Web->>API: POST /api/auth/login/ (old password)
                    API->>DB: check_password(old) is false
                    API-->>Web: 401 invalid_credentials
                    Web-->>U: Reject sign-in

                    U->>Web: Submit new password at /login
                    Web->>API: POST /api/auth/login/ (new password)
                    API->>DB: check_password(new) is true, clear lockout, rotate session key
                    API-->>Web: 200 user (must_change_password=false) + sessionid cookie
                    Web-->>U: Enter role workspace (no AUTH-11 gate)
                end
            end
        end
    end
```

**Figure 2:** Link validation, password validation, atomic token consumption, `AUTH-11` flag clearing, session invalidation, and post-reset sign-in with rejection of the old password.

---

## 4. Error and alternative-path summary

| Condition | HTTP / UI result | Token or user side effect |
|---|---|---|
| Submitted email is malformed | `400 validation_error`; inline frontend email error | None |
| Submitted email is not registered | Same generic `200 reset_requested` as the registered case | No token issued, no email sent |
| CSRF cookie/header missing or invalid | `403 forbidden` | None |
| `auth_password_reset` throttle exceeded | `429 too_many_requests`; frontend shows “Too many attempts” | None |
| Network failure before response | Frontend `network_error`; connection-issue banner | Unknown; frontend asks user to retry |
| Email delivery failure | `5xx` / frontend `server_error` | Reset request does not return success; no token rollback is implemented for this endpoint |
| Token missing in the UI | Invalid-link banner; no confirmation POST | None |
| Token/password field missing | `400 validation_error` | Token not consumed |
| Weak server-side password | `400 weak_password` | Token not consumed |
| Unknown, wrong-purpose, or superseded token | `400 invalid_token`; request-new-link action | None |
| Used token | `400 token_used`; request-new-link action | Already consumed; no further change |
| Expired token | `400 expired_token`; request-new-link action | Token remains expired and unconsumed |
| Successful confirmation | `200 password_reset` | Token consumed; password hash updated; `must_change_password=false`; lockout cleared; existing session auth hash invalidated |
| Old password at later login | `401 invalid_credentials` | Failed-login counter is incremented by `LoginView` |
| New password at later login | `200 OK` with `sessionid` and `must_change_password=false` | Lockout cleared, Django session key rotated, `last_login` updated |

---

## 5. Implementation and test cross-check

| Diagram claim | Implementation source | Existing test evidence |
|---|---|---|
| Generic response for known/unknown email | `backend/accounts/views.py`, `PasswordResetRequestView`; `docs/api/auth.md` §7 | `PasswordResetTests.test_known_and_unknown_email_get_the_same_answer` |
| Case-insensitive email, 1-hour reset TTL, unchanged 24-hour verification TTL | `backend/accounts/models.py`, `EMAIL_VERIFICATION_TOKEN_TTL`, `PASSWORD_RESET_TOKEN_TTL`; `PasswordResetRequestSerializer` | `PasswordResetTests.test_case_insensitive_email_matching_and_1h_expiry` |
| Previous unused tokens deleted; newest link only | `PasswordResetRequestView` under `select_for_update` | `PasswordResetTests.test_only_the_newest_link_works`, `test_only_the_newest_link_exists_in_db`; `PasswordResetConcurrencyTests.test_concurrent_reset_requests_leave_only_newest_usable_token` |
| Verification tokens rejected | Confirm query filters `purpose=password_reset` | `PasswordResetTests.test_email_verification_token_cannot_reset_password` |
| Invalid, used, expired, weak, and missing-field rejection | `PasswordResetConfirmSerializer`, `PasswordResetConfirmView` | `PasswordResetTests.test_unknown_token_is_rejected`, `test_expired_link_is_rejected`, `test_full_flow_changes_password_and_signs_in`, `test_weak_password_is_rejected_and_password_unchanged`, `test_confirm_rejects_missing_token_and_missing_password`, `test_failed_reset_preserves_password_lockout_and_must_change_flag` |
| CSRF and shared 5/hour throttle | `EnforceCsrfOnlyAuthentication`, `ScopedRateThrottle`, `config/settings.py` | `PasswordResetTests.test_csrf_enforced_on_password_reset_endpoints`, `test_password_reset_throttle_returns_429` |
| Atomic consumption, lock ordering, one concurrent winner | `PasswordResetConfirmView` transaction and `select_for_update` | `PasswordResetConcurrencyTests.test_concurrent_confirm_allows_only_one_success`, `test_concurrent_request_and_confirm_do_not_deadlock` |
| `AUTH-11` flag cleared and lockout reset | `PasswordResetConfirmView` success update | `PasswordResetTests.test_reset_clears_a_login_lockout`, `test_reset_clears_must_change_password_for_forced_change_roles`, `test_reset_succeeds_for_all_five_roles_without_changing_role_or_status` |
| Existing sessions invalidated | Django `set_password()` auth-hash change; no explicit session delete in the endpoint | `PasswordResetTests.test_password_reset_invalidates_existing_sessions` |
| New password signs in; old password is rejected | `LoginView.check_password`; frontend `login()` | `PasswordResetTests.test_full_flow_changes_password_and_signs_in`, `test_reset_clears_must_change_password_for_forced_change_roles` |
| Frontend CSRF, proxy, error mapping, policy bootstrap | `frontend/lib/api/auth.ts`, `frontend/components/auth/*.tsx`, `frontend/next.config.ts` | Backend tests plus S2-23/S2-24/S2-25 manual verification worklogs |

---

## 6. Review notes and limitations

- No existing `AUTH-03` / `RET-99` sequence diagram was found; this is a new ticket-scoped document, not a duplicate of the existing `D-03` account-creation diagram.
- The diagrams document implemented behavior only. S2-25 recorded the patient reset retest as rate-limited/not confirmed; this document does not claim that unconfirmed manual outcome.
- The S2-25 worklog noted mojibake in password-reset response strings. On the reviewed `2e53e6c` checkout, `backend/accounts/views.py` contains valid UTF-8 em dashes in those strings; the reported issue was not reproduced and no change was made.
- Mermaid source was structurally reviewed for balanced `alt`/`else`/`opt`/`end` fragments and checked against `git diff --check`. No PNG was generated because no Mermaid renderer is installed in the repository checkout.
- Manual review should focus on the ordering of token validation before token consumption, the generic registered/unregistered response, the 1-hour TTL versus the unchanged 24-hour verification TTL, the `AUTH-11` flag clear, and the session-auth-hash explanation.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-AUTH-03-password-reset-sequence.md` (new)
- `docs/ai/worklog/2026-12-21-jawad-SD-AUTH-03-password-reset-sequence.md` (new)
