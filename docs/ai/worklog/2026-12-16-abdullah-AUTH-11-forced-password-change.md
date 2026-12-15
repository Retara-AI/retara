# AUTH-11 (S1-5) - Forced password change at first login
- Date: 2026-12-16
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `feature/PasswordChange` / pending PR

## What I changed
- **Backend effective flag & AuditLog action (`backend/accounts/models.py`, `serializers.py`)**:
  - Added `FORCED_CHANGE_ROLES = frozenset({RoleCode.CLINIC_ADMIN, RoleCode.DOCTOR, RoleCode.PHARMACY_USER})` and `User.requires_password_change` (`must_change_password` AND `role.code in FORCED_CHANGE_ROLES`).
  - Updated `serialize_user()` so `login`, `/api/auth/me/`, and `/api/auth/change-password/` return `must_change_password: user.requires_password_change` (patients and Super Admins always get `false`).
  - Added `AuditLog.Action.PASSWORD_CHANGED` (`"password_changed"`).
- **Backend global gate & endpoint (`backend/accounts/permissions.py`, `views.py`, `urls.py`, `backend/config/settings.py`)**:
  - Added `PasswordChangeCompleted` (with `PasswordChangeRequired` `403` `{code: "password_change_required"}`) to `REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]` and to all protected views that override `permission_classes`.
  - Set `allow_pending_password_change = True` ONLY on `GET /api/auth/csrf/`, `GET /api/auth/me/`, `POST /api/auth/logout/`, and `POST /api/auth/change-password/`.
  - Implemented `POST /api/auth/change-password/` (`ChangePasswordView`, `ChangePasswordSerializer`):
    - Enforces session auth (`401 not_authenticated`), CSRF, scoped throttle `auth_change_password` (`10/hour` per user -> `429 too_many_requests`), and `requires_password_change` (`403 password_change_not_required` if false — first time only).
    - Validates `current_password` (`400` `errors.current_password`) and `new_password` using Django `validate_password()` (updated `MinimumLengthValidator` in `settings.py` to `min_length=10`, plus `UserAttributeSimilarityValidator`, `CommonPasswordValidator`, `NumericPasswordValidator`, max length `128`) and checks that `new_password` differs from the temporary password (`400` `errors.new_password` list).
    - Inside `transaction.atomic()` with `select_for_update(of=("self",))`: updates password, clears `must_change_password`, resets `failed_login_attempts` and `locked_until`, logs `AuditLog(action="password_changed", entity_type="user", entity_id=user.id, changes={"reason": "first_login"})` with zero sensitive values, and calls `update_session_auth_hash()` (which rotates the session key and preserves the active session while invalidating prior sessions).
- **Dev seed (`backend/accounts/management/commands/seed_dev_users.py`)**:
  - Extended `seed_dev_users` (still refuses when `DEBUG=False`) to create/reset `clinic_pending`, `doctor_pending`, and `pharmacy_pending` (with linked `Clinic`, `Doctor`, and `Pharmacy` records) to `must_change_password=True` and dev-only temporary password `Temp-Pass-123`.
- **Frontend `/change-password` & global gate (`frontend/`)**:
  - Created `frontend/app/change-password/page.tsx` (server-side cookie check against `/api/auth/me/`: unauthenticated -> `/login`, `must_change_password === false` -> `roleToPath(role)`, `true` -> renders `ChangePasswordForm`) and `frontend/components/auth/ChangePasswordForm.tsx` matching the Retara auth theme (`AuthShell`, `AuthForm.module.css`, `LazyMotion`), with `"Temporary password"`, `"New password"`, `"Confirm new password"` (all with show/hide toggles and paste enabled via `allowClipboard`), accessible live helper checklist, verbatim server error rendering, no skip button, and secondary `"Sign out"` button.
  - Updated `frontend/lib/api/auth.ts` with `changePassword()`, global `403 password_change_required` -> `/change-password` redirect in `apiFetch`, and mock-mode cases (`clinic-first`, `doctor-first`, `pharmacy-first` with `"Temp-Pass-123"`).
  - Updated `frontend/proxy.ts` (`matcher` includes `/change-password/:path*`) and added `must_change_password` redirects to `/change-password` in `DashboardRedirect.tsx`, `WorkspaceShell.tsx`, `ClinicAdminShell.tsx`, `DoctorShell.tsx`, `PatientShell.tsx`, and `SuperAdminShell.tsx`.
- **Docs**:
  - Updated `docs/api/auth.md` (contract for `POST /api/auth/change-password/`, allow-list, and rules for `ADM-01`, `CLN-02`, `AUTH-01`, `AUTH-03`) and `docs/ai/DECISIONS.md` (`D-016`).

## Files touched
- `backend/config/settings.py`
- `backend/accounts/models.py`
- `backend/accounts/permissions.py`
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `backend/accounts/management/commands/seed_dev_users.py`
- `frontend/components/auth/AuthField.tsx`
- `frontend/components/auth/AuthForm.module.css`
- `frontend/components/auth/ChangePasswordForm.tsx` (new)
- `frontend/app/change-password/page.tsx` (new)
- `frontend/lib/api/auth.ts`
- `frontend/proxy.ts`
- `frontend/components/dashboard/DashboardRedirect.tsx`
- `frontend/components/dashboard/WorkspaceShell.tsx`
- `frontend/components/clinic-admin/ClinicAdminShell.tsx`
- `frontend/components/doctor/DoctorShell.tsx`
- `frontend/components/patient/PatientShell.tsx`
- `frontend/components/super-admin/SuperAdminShell.tsx`
- `docs/api/auth.md`
- `docs/ai/DECISIONS.md`
- `docs/ai/worklog/2026-12-16-abdullah-AUTH-11-forced-password-change.md` (new)

## How to run and verify
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py seed_dev_users`: created/reset 8 dev accounts (`5` active + `clinic_pending`, `doctor_pending`, `pharmacy_pending`).
- `python manage.py test accounts.tests.ForcedPasswordChangeTests accounts.tests.SeedDevUsersCommandTests --verbosity=2`: `Ran 9 tests` — `OK` on PostgreSQL (`test_retara`).
- `python manage.py test accounts --verbosity=2`: `87/89` passed; the only 2 failures were pre-existing `CsrfTrustedOriginTests` because local untracked `.env` sets `CSRF_TRUSTED_ORIGINS=http://localhost:3000` without `http://127.0.0.1:3000`.
- `npm run lint`, `npx next typegen`, `npx tsc --noEmit`, `npm run build` (`frontend/` with `NEXT_PUBLIC_AUTH_MOCK=false`): all passed with exit code `0`.
- Live same-origin proxy checks (`http://localhost:3000` -> `http://127.0.0.1:8000`) via Python cookie-jar test + `curl.exe`: verified unauthenticated `/change-password` -> `307 /login`, `clinic_pending`/`doctor_pending`/`pharmacy_pending` login `must_change_password=True`, gated `403 password_change_required`, missing CSRF `403`, wrong temp password `400`, weak password `400` server errors, successful change `200` + session key rotation + `/change-password` -> `307 /dashboard/doctor`, old temp password `401`, new password login `must_change_password=False`, and `dev_patient`/`dev_superadmin` redirecting away from `/change-password`.

## Decisions and assumptions
- Recorded `D-016` in `docs/ai/DECISIONS.md` (continued numbering after `D-015`).
- Added `"OPTIONS": {"min_length": 10}` to `MinimumLengthValidator` in `backend/config/settings.py` (was Django default `8`).
- Kept `allowClipboard={false}` default on `AuthField` for `/login` and `/signup`, and passed `allowClipboard` (`true`) on `/change-password` so paste is never blocked there.

## Problems met and how they were fixed
- Importing `RetaraAPIError` in `accounts/permissions.py` caused a circular import (`rest_framework.views` -> `DEFAULT_PERMISSION_CLASSES` -> `permissions.py` -> `exceptions.py` -> `rest_framework.views`). Fixed by defining `PasswordChangeRequired(APIException)` directly in `permissions.py`.
- Views that overrode `permission_classes` in `accounts/views.py` bypassed `DEFAULT_PERMISSION_CLASSES`; added `PasswordChangeCompleted` explicitly to every protected view's `permission_classes`.
- `CsrfTrustedOriginTests` failed locally due to untracked `.env` having only `http://localhost:3000` in `CSRF_TRUSTED_ORIGINS`; noted in results without modifying `.env`.

## Open issues / next steps
- `PasswordResetConfirmView` (`AUTH-03`) in `accounts/views.py` should also clear `must_change_password = False` per the cross-ticket rule documented in `docs/api/auth.md`.
- Run manual visual/interactive checks in Chrome across `360px`, `768px`, `1024px`, and `1440px` viewports using the test checklist.

## Follow-up
- **Existing minimum password length found**: `12` characters across `backend/accounts/serializers.py` (`MIN_PASSWORD_LENGTH = 12` for patient registration and password reset), `frontend/components/auth/SignupForm.tsx`, and `frontend/components/auth/ResetPasswordForm.tsx`, whereas AUTH-11 previously configured `min_length: 10` in `backend/config/settings.py` and hard-coded `10` in `ChangePasswordForm.tsx` and `frontend/lib/api/auth.ts`.
- **Unified single source of truth & policy endpoint**:
  - Defined `PASSWORD_MIN_LENGTH = 12` in `backend/config/settings.py` and wired both `AUTH_PASSWORD_VALIDATORS` (`MinimumLengthValidator`) and `MIN_PASSWORD_LENGTH` in `backend/accounts/serializers.py` to `settings.PASSWORD_MIN_LENGTH`.
  - Added `GET /api/auth/password-policy/` (`PasswordPolicyView`, `AllowAny`, `allow_pending_password_change = True`) returning `{"min_length": settings.PASSWORD_MIN_LENGTH}` and documented it in `docs/api/auth.md` and `docs/ai/DECISIONS.md` (`D-016`).
  - Removed all hardcoded length literals from `frontend/app/change-password/page.tsx`, `frontend/components/auth/ChangePasswordForm.tsx`, and `frontend/lib/api/auth.ts` (`changePassword` mock mode); `/change-password` now reads `min_length` from `/api/auth/password-policy/` (server-side on render + `getPasswordPolicy()` fallback).
- **Side-by-side visual parity (`app/change-password` vs `app/login`)**:
  - Both routes share `AuthShell`, `AuthForm.module.css`, `AuthField`, `Inter` font, and `LazyMotion` (`staggerItem`). Removed the two remaining inline `style` attributes in `ChangePasswordForm.tsx` (`marginTop: "8px"` on `.ruleList` and `textAlign: "center"; marginBottom: "14px"` on `.fieldHint`), moving `.signOutNote` into `AuthForm.module.css` without introducing new colors, fonts, or animations.
- **Verification**:
  - Updated `ForcedPasswordChangeTests` to derive `short` and `numeric_only` inputs from `settings.PASSWORD_MIN_LENGTH`, use a 12-character common password (`"password1234"`), and test `GET /api/auth/password-policy/`.
  - `python manage.py test accounts.tests.ForcedPasswordChangeTests accounts.tests.SeedDevUsersCommandTests accounts.tests.RegistrationApiTests accounts.tests.PasswordResetTests --verbosity=2`: **27/27 passed** on PostgreSQL.
  - `python manage.py makemigrations --check --dry-run`: `No changes detected`.
  - `npm run lint`, `tsc --noEmit`, `npm run build` (`frontend/`): all passed (`0` errors).
