# Decisions
| ID | Decision | Date | By |
|---|---|---|---|
| D-001 | Monorepo: backend, frontend, ai-services, docs | 2026-11-17 | team |
| D-002 | PostgreSQL via Docker; SQLite allowed for quick start | 2026-11-17 | team |
| D-003 | Custom User model with role, created before first migration | 2026-11-17 | team |
| D-004 | Django cookie session auth (`HttpOnly`, `SameSite=Lax`) with CSRF (`X-CSRFToken`) behind same-origin Next.js `/api` proxy; 5-attempt lockout for 15 minutes; 30-minute sliding inactivity timeout (`SESSION_COOKIE_AGE=1800`, `SESSION_SAVE_EVERY_REQUEST=True`, `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`) | 2026-12-02 | Abdullah |
| D-010 | `accounts.User` uses Django `AbstractBaseUser` built-in `last_login` column (instead of `last_login_at` in original ERD), plus `PermissionsMixin` fields (`is_superuser`, `groups`, `user_permissions`) and Django auth/session tables | 2026-12-02 | Abdullah |
| D-011 | AUTH-05 RBAC: role → workspace authorization lives in `accounts/permissions.py` as DRF permission classes (`IsPatient`, `IsDoctor`, `IsClinicAdmin`, `IsPharmacyUser`, `IsSuperAdmin`) plus `RoleRequiredMixin`/`role_required`; each role has one `GET /api/workspaces/<slug>/` endpoint and one `/dashboard/<slug>` shell; unauthorised calls return HTTP 403 `{"code": "forbidden"}`. Frontend `/dashboard` redirects by role; `proxy.ts` stays a UX-only session guard. | 2026-12-04 | Mehran |
| D-012 | AUTH-01 patient sign-up: `POST /api/auth/register/` requires `terms_accepted` and `privacy_accepted`, stores a `ConsentRecord`, rejects case-insensitive duplicate emails, requires a 12+ character password with a number and symbol, and creates a Patient with `is_email_verified=False`. A single-use `EmailToken` (24 h) is emailed as `{FRONTEND_URL}/verify-email?token=…`; `GET /api/auth/verify-email/` verifies and activates. Unverified Patients cannot sign in (`email_not_verified`). | 2026-12-04 | Mehran |
