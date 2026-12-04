# AUTH-01 + AUTH-05 - Patient sign-up with email verification and role-based access control
- Date: 2026-12-04
- Member: Mehran Khan
- AI tool and account: OpenCode (opencode / Big Pickle)
- Branch / PR: feature/mehran-AUTH-01-AUTH-05-signup-rbac / not opened yet

## What I changed

### AUTH-01 / S1-9 — patient sign-up API
- Added `ConsentRecord` (one-to-one with the user, terms + privacy flags, accepted timestamp)
  and `EmailToken` (single-use, 24-hour verification token) models.
- Added migration `accounts/migrations/0003_consentrecord_emailtoken.py`.
- Added `RegisterSerializer` with consent enforcement, case-insensitive duplicate-email
  rejection, and the 12-character / number / symbol password rule.
- Added `POST /api/auth/register/`: creates a Patient with `is_email_verified=False`,
  stores consent, issues a token, and emails
  `{FRONTEND_URL}/verify-email?token=…` (console email backend in development).
- Added `GET /api/auth/verify-email/?token=…`: single-use, 24-hour expiry, activates the
  account. Invalid, used and expired tokens return distinct 400 error codes.
- Patients cannot sign in before verifying: `POST /api/auth/login/` returns
  `403 email_not_verified`.
- Added `FRONTEND_URL` to settings and `.env.example`; registered both models in Django admin.

### AUTH-05 / S1-6, S1-7, S1-8 — role-based access control
- Added `backend/accounts/permissions.py`: role → workspace map, DRF permission classes
  (`IsPatient`, `IsDoctor`, `IsClinicAdmin`, `IsPharmacyUser`, `IsSuperAdmin`),
  `RoleRequiredMixin` and `role_required()`.
- Added five `GET /api/workspaces/<slug>/` endpoints; wrong role → `403 forbidden`,
  no session → `401 not_authenticated`.
- Added the role/permission matrix at `docs/sprint1/role_permission_matrix.md`.
- Frontend: `ROLE_WORKSPACE_SLUGS`, `workspaceSlugForRole()` and `getWorkspace()` in
  `lib/api/auth.ts`; `/dashboard` redirects by role; five workspace shells under
  `/dashboard/[workspace]` with sidebar navigation, summary cards, a 403 panel and the
  non-diagnostic disclaimer.

### AUTH-01 / S1-10 — sign-up and verification pages
- `SignupForm` now sends both consent flags and shows a “Check your email” state instead of
  redirecting straight to sign-in.
- Added `/verify-email` page + `VerifyEmailStatus` component (loading / verified / error).

## Files touched
- `backend/accounts/models.py`, `admin.py`, `serializers.py`, `views.py`, `urls.py`, `tests.py`
- `backend/accounts/permissions.py` (new)
- `backend/accounts/migrations/0003_consentrecord_emailtoken.py` (new)
- `backend/accounts/exceptions.py`
- `backend/config/settings.py`
- `backend/config/test_settings.py` (new, SQLite runner for local verification)
- `.env.example`
- `frontend/lib/api/auth.ts`
- `frontend/components/auth/SignupForm.tsx`
- `frontend/components/auth/VerifyEmailStatus.tsx` + `.module.css` (new)
- `frontend/app/verify-email/page.tsx` (new)
- `frontend/components/dashboard/WorkspaceShell.tsx` + `.module.css` (new)
- `frontend/components/dashboard/DashboardRedirect.tsx` (new)
- `frontend/app/dashboard/page.tsx`, `frontend/app/dashboard/[workspace]/page.tsx`
- `frontend/components/dashboard/DashboardStub.tsx` + `.module.css` (removed, replaced by WorkspaceShell)
- `docs/api/auth.md`, `docs/ai/DECISIONS.md`, `docs/database/retara.dbml`
- `docs/sprint1/role_permission_matrix.md` (new)

## How to run and verify

Backend (local SQLite test settings):
```
cd backend
.\.venv\Scripts\python.exe manage.py check --settings=config.test_settings
.\.venv\Scripts\python.exe manage.py test --settings=config.test_settings
```
Result: system check clean; 26 tests passed.

Frontend:
```
cd frontend
npm run lint
npm run build
```
Result: lint clean; build compiled and emitted `/dashboard/[workspace]` and `/verify-email`.

Manual test (PostgreSQL + console email backend):
1. `python manage.py migrate && python manage.py seed_dev_users && python manage.py runserver`
2. `cd frontend && npm run dev`
3. Sign up at `/signup` with a new email; confirm the consent checkbox is required and the
   “Check your email” screen appears. The terminal prints the verification link.
4. Open the link → `/verify-email` shows “Your email is verified”; sign in succeeds.
5. Re-open the same link → “already been used”.
6. Sign in as each seeded dev user and confirm the role-specific workspace loads; open a
   different role's workspace URL → 403 panel.

## Decisions and assumptions
- A Patient row is created with `is_active=True` but `is_email_verified=False`; the login gate
  refuses unverified Patients, which keeps the account from any other authenticated path.
- `full_name` is used only in the verification email; it is not persisted because `USERS`
  has no name column in `docs/database/retara.dbml` (no shared-table change).
- Consent is recorded as a single `ConsentRecord` row with separate terms/privacy booleans;
  the prototype used the same shape.
- Verification tokens are single-use with a fixed 24-hour expiry (prototype parity).
- The frontend session guard in `proxy.ts` remains UX-only; the backend permission classes are
  the authoritative authorization layer.
- No Git executable was on PATH, so a portable MinGit was downloaded to run the clone/branch
  workflow. No commits or pushes were made.

## Problems met and how they were fixed
- The initial download was a ZIP with CRLF noise in Git; reset the working tree and re-applied
  only the intended files, then disabled `core.autocrlf`.
- `makemigrations` appeared to hang; the process had been killed by an earlier cleanup, so it
  was re-run with the test settings and produced migration `0003` cleanly.
- TypeScript narrowing on the workspace result union failed in `next build`; fixed with
  `"key" in result` guards and removed unreachable `status === "success"` branches.

## Open issues / next steps
- Password reset, change-password, and resend-verification pages are outside AUTH-01/AUTH-05.
- Workspace navigation items are shells; their feature tickets will replace the placeholders.
- Email delivery in staging still needs a real `EMAIL_BACKEND`/SMTP configuration.
