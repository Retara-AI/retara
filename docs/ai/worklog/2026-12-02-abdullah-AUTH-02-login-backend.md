# AUTH-02 (S1-2 & S1-3) - User/Role models, session auth API, and frontend integration
- Date: 2026-12-02
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `feature-login` / pending PR

## What I changed
- **S1-2 Models & Migrations (`backend/accounts/`)**:
  - Replaced `AbstractUser` + text `role` field with `Role` model (`id`, `code` unique max 20, `name` unique max 50) and `User(AbstractBaseUser, PermissionsMixin)` matching the ERD (`role` FK `PROTECT`, `created_by` self-FK `SET_NULL`, `username`, lowercase `email` with `UniqueConstraint(Lower("email"))` and functional index, `is_active`, `is_email_verified`, `must_change_password`, `failed_login_attempts` with `CheckConstraint(failed_login_attempts__gte=0)`, `locked_until`, Django's `last_login`, `created_at`, `updated_at`, and `@property is_staff` true for `super_admin`).
  - Added custom `UserManager` whose `get_queryset()` uses `select_related("role")` and implements `create_user(..., role_code)` and `create_superuser`.
  - Registered `Role` and `User` in `backend/accounts/admin.py`.
  - Regenerated `backend/accounts/migrations/0001_initial.py` and added idempotent data migration `backend/accounts/migrations/0002_seed_roles.py` seeding `super_admin`, `clinic_admin`, `doctor`, `pharmacy_user`, `patient`.
- **S1-3 Auth API & Security (`backend/accounts/`, `backend/config/settings.py`)**:
  - Implemented `GET /api/auth/csrf/` (204), `POST /api/auth/login/` (200/401/403/423/429), `POST /api/auth/logout/` (204 idempotent), and `GET /api/auth/me/` (200/401) in `backend/accounts/views.py`, `serializers.py`, and `urls.py`.
  - Added `CookieSessionAuthentication` (`authenticate_header = "Session"` so unauthenticated requests return `401` instead of `403`) and `EnforceCsrfOnlyAuthentication` (enforcing CSRF on anonymous `POST` login/logout endpoints) in `backend/accounts/authentication.py`, plus `retara_exception_handler` in `backend/accounts/exceptions.py` for `not_authenticated` (`401`) and `too_many_requests` (`429`).
  - Configured sliding 30-minute sessions (`SESSION_COOKIE_AGE=1800`, `SESSION_SAVE_EVERY_REQUEST=True`, `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`, `HttpOnly`, `SameSite=Lax`), production HTTPS/HSTS flags when `DEBUG=False`, and `ScopedRateThrottle` (`auth_login`: `20/min` per IP).
  - Enforced timing-safe dummy hash check for unknown identifiers, atomic `select_for_update` failure counter + 15-minute lockout after 5 failed attempts, and `is_active` check only after password match.
  - **Audit hook**: `AuditLog` model does not exist yet in the repo (owned by S1-14), so login/logout auditing is skipped (`audit hook missing`).
- **Tests & Dev Seed (`backend/accounts/tests.py`, `seed_dev_users.py`)**:
  - Added 16 `APITestCase` tests against PostgreSQL covering role seeding, DB constraints, CSRF enforcement, query counts on login and `/me`, case-insensitive email login, identical `401` bodies, 5-attempt lockout & expiry reset, inactive user `403` vs `401`, logout & session expiry, `429` throttle, and `seed_dev_users`.
  - Added idempotent `seed_dev_users` management command (refuses to run when `DEBUG=False`).
- **Frontend Integration & Docs**:
  - Switched `NEXT_PUBLIC_AUTH_MOCK=false` in `frontend/.env.local.example` and `frontend/.env.local`; no frontend code changes were needed for proxy/CSRF integration.
  - Added `docs/api/auth.md`, `docs/database/retara.dbml`, updated `docs/ai/DECISIONS.md` (`D-004`, `D-010`) and `backend/AGENTS.md`.

## Files touched
- `backend/accounts/models.py`
- `backend/accounts/admin.py`
- `backend/accounts/authentication.py`
- `backend/accounts/exceptions.py`
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `backend/accounts/migrations/0001_initial.py`
- `backend/accounts/migrations/0002_seed_roles.py`
- `backend/accounts/management/__init__.py`
- `backend/accounts/management/commands/__init__.py`
- `backend/accounts/management/commands/seed_dev_users.py`
- `backend/config/settings.py`
- `backend/AGENTS.md`
- `frontend/.env.local.example` (gitignored)
- `frontend/.env.local` (gitignored)
- `docs/api/auth.md`
- `docs/database/retara.dbml`
- `docs/ai/DECISIONS.md`
- `docs/ai/worklog/2026-12-02-abdullah-AUTH-02-login-backend.md`

## How to run and verify
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py migrate` (after schema reset): all migrations including `accounts.0001_initial` and `accounts.0002_seed_roles` applied OK on PostgreSQL.
- `python manage.py seed_dev_users`: created 5 dev users (`dev_superadmin`, `dev_clinic`, `dev_doctor`, `dev_pharmacy`, `dev_patient`).
- `python manage.py test --verbosity=2`: `Ran 16 tests in 42.101s` — `OK` (PostgreSQL `test_retara`).
- `npm run lint` & `npm run build` (from `frontend` with `NEXT_PUBLIC_AUTH_MOCK=false`): passed with 0 errors.
- Live proxy verification (`http://localhost:3000` -> `http://127.0.0.1:8000` via `curl.exe` and HTTP cookie jar): verified `204` CSRF cookie, `403` missing CSRF rejection, `401` invalid credentials, `200` login + `HttpOnly` `sessionid`, `200` `/api/auth/me/`, `200` `/dashboard` with session cookie vs `307 -> /login` without cookie, `204` logout, and `401` `/api/auth/me/` after logout.

## Decisions and assumptions
- Recorded `D-004` (Django cookie sessions + CSRF behind Next `/api` proxy, 5-attempt / 15-minute lockout, 30-minute sliding inactivity timeout) and `D-010` (`last_login` + `PermissionsMixin` columns/tables) in `docs/ai/DECISIONS.md`.
- Regenerated `accounts/0001_initial.py` cleanly per user confirmation; teammates pulling this branch must reset their local Postgres volume (`docker compose down -v && docker compose up -d && python manage.py migrate`).
- Audit logging skipped (`audit hook missing`) until S1-14 adds `AuditLog`.

## Problems met and how they were fixed
- DRF's `@api_view` wraps views in `csrf_exempt`, and `SessionAuthentication` skips `enforce_csrf` when `request.user` is anonymous. Added `EnforceCsrfOnlyAuthentication` and switched auth endpoints to class-based `APIView` so anonymous `POST /api/auth/login/` and `POST /api/auth/logout/` strictly enforce CSRF (`403` when missing/invalid).
- `ScopedRateThrottle` requires `throttle_scope = "auth_login"` directly on the view class; switching `LoginView` to `APIView` activated the `20/min` throttle (`429`).
- Docker Desktop pipe was not running locally, while PostgreSQL was already listening on `localhost:5432`; reset the `public` schema cleanly and ran migrations + full `APITestCase` suite against PostgreSQL.

## Open issues / next steps
- Notify teammates in Slack before they pull so they run `docker compose down -v` and re-run `migrate` + `seed_dev_users`.
- Interactive browser DevTools verification could not connect earlier (`DevToolsActivePort` missing); complete the manual browser checks listed below.
- Coordinate with S1-14 (`AuditLog`) to wire `login_success`, `login_failed`, `account_locked`, and `logout` audit records without touching `accounts` migrations.
