# Architecture
Apps and dev ports:
- `landing/` (Next.js, port `3001`): public marketing site; links to `frontend/` via `NEXT_PUBLIC_APP_URL`.
- `frontend/` (Next.js, port `3000`): product app (auth & dashboards); links back to `landing/` via `NEXT_PUBLIC_LANDING_URL` on auth screens and proxies `/api/*` to Django.
- `backend/` (Django REST, port `8000`): core API + PostgreSQL (`5432`).
- `ai-services/` (FastAPI, port `8001`): AI service called only by Django.

Browser -> Next.js (dev proxy /api) -> Django REST -> PostgreSQL; Django -> FastAPI (AI).
Sprint 1 tables: User (with role, must_change_password), Clinic, Pharmacy, DoctorProfile,
ConsentRecord, EmailToken, AuditLog.
Auth mechanism (session vs token) is decided in ticket S1-3; record the choice in DECISIONS.md.