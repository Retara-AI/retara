# D-03: Account Creation Sequence Diagrams (Super Admin & Clinic Administrator)

- **Ticket**: `RET-46 / D-03`
- **Related Stories**: `ADM-01` (Super Admin creates clinic and pharmacy accounts), `CLN-02` / `CLN-01` (Clinic Administrator creates doctor accounts), `AUTH-11` (Forced password change on first login)
- **Author**: Muhammad Umar Zarar

---

## 1. Participant / Lifeline Glossary

| Participant | Layer | Responsibility |
|---|---|---|
| **Super Admin** | Actor | Platform administrator creating `clinic_admin` and `pharmacy_user` accounts. |
| **Clinic Administrator** | Actor | Clinic manager creating `doctor` accounts scoped strictly to their own `Clinic`. |
| **Next.js Web App** | Frontend (`:3000`) | Renders workspace UI, fetches CSRF cookie (`GET /api/auth/csrf/`), and proxies `/api/*` requests with `credentials: "include"` and `X-CSRFToken`. |
| **Django REST API** | Backend (`:8000`) | Enforces session auth, CSRF, RBAC (`IsSuperAdmin` / `IsClinicAdmin`), input validation, temporary password generation, atomic DB writes, and email dispatch. |
| **PostgreSQL DB** | Database (`:5432`) | Stores `accounts_user` (`User`), `clinic` (`Clinic`), `pharmacy` (`Pharmacy`), `doctor` (`Doctor`), and immutable `audit_log` (`AuditLog`) rows inside `transaction.atomic()`. |
| **Email Service** | SMTP / Console Backend | Dispatches initial credentials via `django.core.mail.send_mail(..., fail_silently=False)`. |
| **Invited Admin / Invited Doctor** | Recipient Actor | Receives temporary credentials by email and completes mandatory password change at first sign-in. |

---

## 2. Flow A — Account Creation by Super Admin (`ADM-01`)

![Figure 1: D-03 Sequence Diagram — Account Creation by Super Admin (ADM-01) and First-Login Password Change](./D-03-super-admin-account-sequence.png)

*Figure 1: D-03 Sequence Diagram — Account Creation by Super Admin (ADM-01) and First-Login Password Change.*

<details>
<summary>Mermaid source (Flow A)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor SA as Super Admin
    participant Web as Next.js Web App
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Mail as Email Service
    actor Inv as Invited Admin

    SA->>Web: Submit clinic or pharmacy form (email, username, role, name, full_name)
    Web->>API: GET /api/auth/csrf/ (if csrftoken missing)
    API-->>Web: 204 No Content (Set-Cookie csrftoken)
    Web->>API: POST /api/admin/accounts/ (Session cookie + X-CSRFToken)

    API->>API: Validate Session + CSRF + IsSuperAdmin
    alt Unauthenticated, non-super_admin, or bad CSRF
        API-->>Web: 401 not_authenticated / 403 forbidden
        Web-->>SA: Display authorization error
    else Authorized Super Admin
        API->>API: Normalize email and username, validate role (clinic_admin or pharmacy_user)
        API->>DB: Check email__iexact & username uniqueness
        alt Invalid role, malformed input, or duplicate
            API-->>Web: 400 validation_error / invalid_role / email_taken / username_taken
            Web-->>SA: Render inline validation error
        else Valid input
            API->>API: Generate 16-char random password (must_change_password=True)
            API->>DB: BEGIN transaction.atomic()
            API->>DB: INSERT accounts_user (created_by=Super Admin, must_change_password=True)
            alt role == clinic_admin
                API->>DB: INSERT clinic (admin_user_id=user.id, name)
            else role == pharmacy_user
                API->>DB: INSERT pharmacy (user_id=user.id, name)
            end
            API->>DB: INSERT audit_log (action=account_created, changes without password)
            API->>Mail: send_mail(Login URL, Username, Temporary password)
            alt Email delivery fails
                Mail-->>API: SMTP / backend error
                API->>DB: ROLLBACK transaction (User, Clinic/Pharmacy, AuditLog discarded)
                API-->>Web: 503 email_delivery_failed (or 502)
                Web-->>SA: Show delivery failure, no account created
            else Email delivered
                Mail-->>Inv: Deliver temporary credentials email
                API->>DB: COMMIT transaction
                API-->>Web: 201 Created (user + organization, no plaintext password)
                Web-->>SA: Close modal, show confirmation banner, prepend row
            end
        end
    end

    Note over Inv,DB: First-Login Forced Password Change (AUTH-11)
    Inv->>Web: Open /login and submit username/email + temporary password
    Web->>API: POST /api/auth/login/ (CSRF + credentials)
    API->>DB: Verify password, reset lockout, create session
    API-->>Web: 200 OK (user.must_change_password = true)
    Web-->>Inv: Redirect to /change-password (blocks workspace)
    Inv->>Web: Submit new strong password (12+ chars, number, symbol)
    Web->>API: POST /api/auth/change-password/
    API->>DB: Update password hash & set must_change_password = false
    API-->>Web: 200 OK -> redirect to Clinic/Pharmacy workspace
```

</details>

---

## 3. Flow B — Doctor Account Creation by Clinic Administrator (`CLN-02` / `CLN-01`)

![Figure 2: D-03 Sequence Diagram — Doctor Account Creation by Clinic Administrator (CLN-02 / CLN-01) and First-Login Password Change](./D-03-clinic-admin-doctor-sequence.png)

*Figure 2: D-03 Sequence Diagram — Doctor Account Creation by Clinic Administrator (CLN-02 / CLN-01) and First-Login Password Change.*

<details>
<summary>Mermaid source (Flow B)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor CA as Clinic Administrator
    participant Web as Next.js Web App
    participant API as Django REST API
    participant DB as PostgreSQL DB
    participant Mail as Email Service
    actor Doc as Invited Doctor

    CA->>Web: Submit doctor details (email, username, full_name, specialty)
    Web->>API: GET /api/auth/csrf/ (if csrftoken missing)
    API-->>Web: 204 No Content (Set-Cookie csrftoken)
    Web->>API: POST /api/clinic/doctors/ (Session cookie + X-CSRFToken)

    API->>API: Validate Session + CSRF + IsClinicAdmin
    alt Unauthenticated, non-clinic_admin, or bad CSRF
        API-->>Web: 401 not_authenticated / 403 forbidden
        Web-->>CA: Display authorization error
    else Authorized Clinic Administrator
        API->>DB: Resolve Clinic WHERE admin_user_id = request.user.id
        API->>API: Normalize email and username, validate doctor fields
        API->>DB: Check email__iexact & username uniqueness
        alt Missing clinic, invalid fields, or duplicate
            API-->>Web: 400 validation_error / email_taken / username_taken
            Web-->>CA: Render inline validation error
        else Valid input
            API->>API: Generate 16-char random password (must_change_password=True)
            API->>DB: BEGIN transaction.atomic()
            API->>DB: INSERT accounts_user (role=doctor, created_by=Clinic Admin, must_change_password=True)
            API->>DB: INSERT doctor (user_id=user.id, clinic_id=clinic.id, full_name)
            API->>DB: INSERT audit_log (action=account_created, changes without password)
            API->>Mail: send_mail(Login URL, Username, Temporary password, Clinic name)
            alt Email delivery fails
                Mail-->>API: SMTP / backend error
                API->>DB: ROLLBACK transaction (User, Doctor, AuditLog discarded)
                API-->>Web: 503 email_delivery_failed (or 502)
                Web-->>CA: Show delivery failure, no doctor created
            else Email delivered
                Mail-->>Doc: Deliver temporary credentials email
                API->>DB: COMMIT transaction
                API-->>Web: 201 Created (user + doctor profile, no plaintext password)
                Web-->>CA: Show confirmation & update clinic doctor list
            end
        end
    end

    Note over Doc,DB: First-Login Forced Password Change (AUTH-11)
    Doc->>Web: Open /login and submit username/email + temporary password
    Web->>API: POST /api/auth/login/ (CSRF + credentials)
    API->>DB: Verify password, reset lockout, create session
    API-->>Web: 200 OK (user.must_change_password = true)
    Web-->>Doc: Redirect to /change-password (blocks /doctor workspace)
    Doc->>Web: Submit new strong password (12+ chars, number, symbol)
    Web->>API: POST /api/auth/change-password/
    API->>DB: Update password hash & set must_change_password = false
    API-->>Web: 200 OK -> redirect to /doctor workspace
```

</details>

---

## 4. Step-by-Step Narrative Walkthrough

### Flow A — Super Admin Account Creation (`ADM-01`)
1. **Authentication & RBAC Guard**: The Next.js frontend ensures a `csrftoken` cookie via `GET /api/auth/csrf/` and sends `POST /api/admin/accounts/` with the `sessionid` cookie and `X-CSRFToken` header. Django enforces `CookieSessionAuthentication` and `IsSuperAdmin` (`RoleCode.SUPER_ADMIN`).
2. **Input Normalization & Validation**: `email` is trimmed and lowercased; `username` is trimmed and checked against `UnicodeUsernameValidator`; `role` is restricted strictly to `clinic_admin` or `pharmacy_user`. Duplicate emails (case-insensitive) and duplicate usernames are rejected with `400` before any database write.
3. **Atomic Persistence & Audit Trail**: Inside `transaction.atomic()`, Django generates a 16-character cryptographically random temporary password (`must_change_password=True`, `is_active=True`, `is_email_verified=True`), creates `User` (`created_by=request.user`), creates the linked `Clinic` (`admin_user=user`) or `Pharmacy` (`user=user`), and writes an immutable `AuditLog` (`action="account_created"`, `entity_type="user"`, `entity_id=user.id`, `ip_address`, and non-sensitive metadata in `changes`—never storing the temporary password).
4. **Temporary Credentials Email & Rollback**: Django dispatches the temporary credentials email (`fail_silently=False`) inside the transaction. If email delivery fails, the transaction rolls back completely so no orphaned `User`, `Clinic`/`Pharmacy`, or `AuditLog` row remains. On success, `201 Created` returns the serialized user and organization without any plaintext password.

### Flow B — Clinic Administrator Doctor Creation (`CLN-02` / `CLN-01`)
1. **Scoped Authorization**: A signed-in Clinic Administrator submits the doctor creation request with session + CSRF cookies. Django verifies `IsClinicAdmin` and resolves the admin's own `Clinic` (`Clinic.objects.get(admin_user=request.user)`), preventing cross-clinic doctor creation.
2. **Atomic User, Doctor & Audit Creation**: After validating unique email/username and doctor fields, Django generates a temporary password (`must_change_password=True`) and atomically creates `User` (`role="doctor"`, `created_by=clinic_admin`), `Doctor` (`user_id`, `clinic_id`, `full_name` synced with `User.full_name`), and `AuditLog`.
3. **Email Lifecycle & Rollback**: Initial credentials are emailed to the doctor inside `transaction.atomic()`; any email failure rolls back all writes.

### Temporary Credentials Email Contents & First-Login Lifecycle (`AUTH-11`)

Every initial credentials email contains:
- **Login URL**: `{FRONTEND_URL}/login`
- **Username**: The provisioned account's login `username` (plus registered `email`)
- **Temporary Password**: A 16-character cryptographically random password meeting Retara's password policy (12+ chars, uppercase, lowercase, digit, symbol)
- **Mandatory Password Change Notice**: Informs the recipient that a password change is required on first sign-in (`must_change_password=True`)

Lifecycle:
1. Both provisioned accounts start with `must_change_password=True` and `is_email_verified=True` (vetted and provisioned directly by an administrator).
2. On first sign-in (`POST /api/auth/login/`), Django returns `user.must_change_password = true`, and the frontend gates all workspace routes to `/change-password`.
3. Once the user submits a new strong password to `POST /api/auth/change-password/`, Django updates the password hash, sets `must_change_password = False`, and unlocks the user's role workspace.

---

## 5. Error & Alternative Paths

| Condition | HTTP Status | Error Code | Side Effects |
|---|---|---|---|
| Missing or expired `sessionid` | `401` | `not_authenticated` | None |
| Wrong role or missing/invalid `X-CSRFToken` | `403` | `forbidden` | None |
| Missing/malformed fields | `400` | `validation_error` | None |
| Role outside `{clinic_admin, pharmacy_user}` (Flow A) | `400` | `invalid_role` | None |
| Email already registered (case-insensitive) | `400` | `email_taken` | None |
| Username already registered | `400` | `username_taken` | None |
| Email backend / SMTP failure | `503` / `502` | `email_delivery_failed` | Full DB rollback (`User`, `Clinic`/`Pharmacy`/`Doctor`, `AuditLog`) |
