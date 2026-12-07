# Decisions
| ID | Decision | Date | By |
|---|---|---|---|
| D-001 | Monorepo: backend, frontend, ai-services, docs | 2026-11-17 | team |
| D-002 | PostgreSQL via Docker; SQLite allowed for quick start | 2026-11-17 | team |
| D-003 | Custom User model with role, created before first migration | 2026-11-17 | team |
| D-004 | Django cookie session auth (`HttpOnly`, `SameSite=Lax`) with CSRF (`X-CSRFToken`) behind same-origin Next.js `/api` proxy; 5-attempt lockout for 15 minutes; 30-minute sliding inactivity timeout (`SESSION_COOKIE_AGE=1800`, `SESSION_SAVE_EVERY_REQUEST=True`, `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`) | 2026-12-02 | Abdullah |
| D-010 | `accounts.User` uses Django `AbstractBaseUser` built-in `last_login` column (instead of `last_login_at` in original ERD), plus `PermissionsMixin` fields (`is_superuser`, `groups`, `user_permissions`) and Django auth/session tables | 2026-12-02 | Abdullah |
