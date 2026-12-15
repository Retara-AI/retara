# S1-18 - Build Doctor Management Page for Clinic Administrator
- Date: 2026-12-15
- Member: Jawad Ahmad
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/jawad-S1-18-doctor-management-ui` / #38 (PR not opened yet)
- User story: `CLN-02`
- Dependency: `S1-17` (PR #88)

## What I changed
### Minimal Backend Extension (`GET /api/clinic/doctors/`)
- Added `serialize_clinic_doctor(doctor)` in `backend/accounts/serializers.py` returning roster fields (`id`, `user_id`, `username`, `email`, `full_name`, `clinic_id`, `clinic_name`, `specialty`, `license_number`, `availability`, `is_active`, `user_is_active`, `must_change_password`, `created_at`, `updated_at`) with no passwords, hashes, or tokens.
- Extracted `_resolve_active_clinic(user)` and added `get()` to `ClinicDoctorCreateView` (`GET /api/clinic/doctors/`) in `backend/accounts/views.py`:
  - Guarded by `IsAuthenticated, IsClinicAdmin` (`401 not_authenticated`, `403 forbidden`).
  - Derives clinic strictly from `Clinic.objects.filter(admin_user=request.user).first()` (`400 clinic_not_found` if missing, `403 forbidden` if inactive) and rejects mismatched `clinic_id` / `clinic` query parameters via `_reject_mismatched_clinic_override`.
  - Computes clinic-wide `summary` totals (`total_doctors`, `active_accounts`, `pending_password_change`, `inactive_accounts`, `specialties_count`, `specialties`) across the complete authorized clinic queryset before search/filter pagination.
  - Supports `?q=` (substring match across `full_name`, `specialty`, `user__email`, `user__username`), `?specialty=` (case-insensitive exact match), `?status=` (`active`, `pending_password_change`, `inactive`), and DRF `PageNumberPagination` (`10` items/page).
  - Preserved all S1-17 `POST /api/clinic/doctors/` functionality without any database schema or migration changes.
- Added `ClinicDoctorListTests` (5 test methods) in `backend/accounts/tests.py` covering empty rosters, listing with availability and account status, search/specialty/status filters, pagination with clinic-wide summary totals, unauthenticated/role rejections, cross-clinic isolation, and sensitive-field non-exposure.
- Documented `GET /api/clinic/doctors/` in `docs/api/clinic.md`.

### Frontend Routing, Clinic Admin Shell, and Doctor Management UI
- Updated `roleToPath()` in `frontend/lib/api/auth.ts` so `clinic_admin` lands on `/clinic-admin`.
- Added `/clinic-admin/:path*` to `frontend/proxy.ts` and added server-side redirect from `/dashboard/clinic-admin` to `/clinic-admin` in `frontend/app/dashboard/[workspace]/page.tsx`.
- Created `frontend/lib/api/clinic.ts` with typed `listClinicDoctors()` and `createClinicDoctor()` clients using same-origin `apiFetch` (`credentials: "include"`, `X-CSRFToken`), handling `201`, `400` (`validation_error`, `email_taken`, `username_taken`, `clinic_not_found`), `401`, `403`, `503` (`email_delivery_failed`), and network errors.
- Created `frontend/components/clinic-admin/ClinicAdminShell.tsx` and `ClinicAdminShell.module.css` matching the Figma Frame 20 workspace shell (`retara` branding, `Clinic admin workspace` card showing the real clinic name, `Dashboard` and `Doctors` links, explicit `Soon` indicators for Sprint 2 `Appointments`, `Clinic settings`, `Help center`, and `Settings`, breadcrumb, `Search Retara...` with `⌘K` shortcut, notification popover, profile display, `Sign out`, and responsive mobile drawer).
- Created `frontend/components/clinic-admin/ClinicOverview.tsx` and `frontend/app/clinic-admin/page.tsx` (`/clinic-admin`) rendering real clinic doctor counts and team list alongside explicit Sprint 2 planned states for appointment/utilization cards (no fabricated numbers).
- Created `frontend/components/clinic-admin/DoctorManagementPage.tsx`, `frontend/components/clinic-admin/OnboardDoctorModal.tsx`, and `frontend/app/clinic-admin/doctors/page.tsx` (`/clinic-admin/doctors`) matching Figma Frames 22 and 23:
  - Header with real clinic eyebrow, `Your clinical team`, and `+ Onboard doctor` button.
  - 4 KPI cards (`Total doctors`, `Active accounts`, `Pending password change`, and `Consultations this month` marked `Unavailable` for Sprint 2), clearing stale counts and showing a `Retry` action on API errors.
  - Search (`name`, `specialty`, `email`), `Specialty` dropdown, `Account status` dropdown, `Reset filters`, empty states, pagination controls, `Not set` schedule fallback, accurate status badges (`Active`, `Pending password change`, `Inactive`), and a read-only `View details` dialog stating Sprint 1 edit/deactivation limitations.
  - Accessible `Onboard a doctor` modal with `Full name`, `Work email`, auto-suggested/editable `Username`, `Specialty` dropdown, `Medical registration number` (`license_number`), honest credential-delivery callout, focus trap, Escape-to-close, focus restoration, inline validation, duplicate-submission prevention, and input preservation on recoverable errors.

## Files touched
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/tests.py`
- `docs/api/clinic.md`
- `frontend/lib/api/auth.ts`
- `frontend/lib/api/clinic.ts` (new)
- `frontend/proxy.ts`
- `frontend/app/dashboard/[workspace]/page.tsx`
- `frontend/components/clinic-admin/ClinicAdminShell.module.css` (new)
- `frontend/components/clinic-admin/ClinicAdminShell.tsx` (new)
- `frontend/components/clinic-admin/ClinicOverview.tsx` (new)
- `frontend/components/clinic-admin/DoctorManagementPage.tsx` (new)
- `frontend/components/clinic-admin/OnboardDoctorModal.tsx` (new)
- `frontend/app/clinic-admin/page.tsx` (new)
- `frontend/app/clinic-admin/doctors/page.tsx` (new)
- `docs/ai/worklog/2026-12-15-jawad-S1-18-doctor-management-ui.md` (new)

## How to run and verify
### Automated Verification (Executed)
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`82/82` passed in `272.732` seconds).
- `cd frontend && npm run lint`: passed (ESLint exit code `0`).
- `cd frontend && npx next typegen && npx tsc --noEmit`: passed (TypeScript exit code `0`).
- `cd frontend && npm run build`: passed (Next.js production build emitted `/clinic-admin`, `/clinic-admin/doctors`, `/dashboard/[workspace]`, and `Proxy`).

### Live HTTP / Same-Origin Proxy Checks (Executed against `http://localhost:3000` + `http://localhost:8000`)
- Unauthenticated `GET /clinic-admin`, `GET /clinic-admin/doctors`, `GET /dashboard/clinic-admin` all returned `307` redirect to `/login`.
- Signed in as `dev_clinic` via `POST /api/auth/login/` with CSRF (`200 OK`, role `clinic_admin`).
- Authenticated `GET /clinic-admin` (`200 OK`), `GET /clinic-admin/doctors` (`200 OK`), `GET /dashboard/clinic-admin` (`307` -> `/clinic-admin`), and `GET /api/clinic/doctors/` (`200 OK`, clinic `Retara Dev Eye Clinic`, `count=2`).

### Manual Browser Verification (Executed)
- **Desktop UI & Figma comparison**: Completed on `/clinic-admin` and `/clinic-admin/doctors`.
- **Doctor onboarding & roster refresh**: Doctor onboarding succeeded; automatic roster refresh and summary KPI counts updated as expected.
- **Search & filters**: Doctor name search and empty-results state verified; `Specialty` and `Account status` filters verified.
- **Duplicate validation & console**:
  - Duplicate email rejection verified (`400 Bad Request`).
  - Duplicate username rejection: initial test showed a discrepancy; retest confirmed duplicate username rejection (`400 Bad Request`).
  - Browser console showed two HTTP `400` responses consistent with duplicate account validation.
- **Username auto-suggestion (code-verified in `OnboardDoctorModal.tsx`)**: `suggestUsername(email, fullName)` derives the suggested username from the work email local-part (falling back to `fullName` with leading `Dr.`/`Dr ` stripped when email local-part is empty), lowercases and sanitizes characters outside `[a-z0-9._-]` to `_`, trims leading/trailing `_`, and caps length at `150`. Auto-suggestion updates `username` on name/email changes until the user enters a non-whitespace custom username (`usernameEdited = true`), and resumes if the user clears the field (`usernameEdited = false`).
- **Doctor details modal**: Verified read-only doctor details dialog.
- **Mobile layout (`393 × 852`)**: Verified mobile layout, mobile sidebar drawer, horizontal table scrolling, and onboarding modal.
- **Role/route access check & unverified item**:
  - Patient dashboard (`/dashboard/patient`) was reached after signing in as a patient.
  - Direct navigation by an authenticated non-`clinic_admin` user (e.g., `dev_patient`) to `/clinic-admin` or `/clinic-admin/doctors` to confirm client-side protected-route redirection in the browser was **not confirmed** during manual testing and remains unverified in a live browser session (code guard in `ClinicAdminShell.tsx` and API `403` enforcement in `ClinicDoctorListTests` remain intact).

### Manual Testing Reference Steps
1. Ensure Docker PostgreSQL (`localhost:5432`), Django backend (`backend\.venv\Scripts\python.exe backend\manage.py runserver`), and Next.js frontend (`cd frontend && npm run dev`) are running.
2. Open an incognito/logged-out browser at `http://localhost:3000/clinic-admin/doctors` and verify it redirects to `/login`.
3. Sign in at `http://localhost:3000/login` using `dev_clinic` / `dev-only-pass-123`.
4. Verify post-login redirect lands on `http://localhost:3000/clinic-admin`, and visiting `http://localhost:3000/dashboard/clinic-admin` redirects to `/clinic-admin`.
5. On `/clinic-admin`, confirm the sidebar displays `Retara Dev Eye Clinic`, Sprint 2 appointment/utilization cards show `Planned` (not fabricated Figma numbers), and the `Clinical team` panel lists real clinic doctors.
6. Click `Doctors` in the sidebar to open `/clinic-admin/doctors`. Verify summary cards, real doctor rows, `Not set` schedules (where absent), status badges, and click `View details` -> confirm details dialog opens and `Escape` closes it.
7. Test searching by doctor name, email, and specialty; test `Specialty` and `Account status` dropdowns; click `Reset filters`.
8. Click `+ Onboard doctor`, test empty submission and invalid email/username validation, test duplicate email (`doctor@retara.local`) and duplicate username (`dev_doctor` with a fresh unused email so `email_taken` does not short-circuit `username_taken`) rejection while preserving inputs, then submit a new fictional `.local` doctor.
9. Confirm loading state (`Sending invitation...`), modal closure, success banner, roster refresh showing the new doctor as `Pending password change`, and temporary credentials printed in the Django backend terminal.
10. Test keyboard navigation (`Tab` / `Shift+Tab` focus trap, `Escape` close), and check mobile (`393 × 852`) and tablet (`768 × 1024`) viewports for responsive layout, table scrolling, onboarding modal, and sidebar drawer.
11. Sign out, sign in as `dev_patient` (`dev-only-pass-123`), visit `/clinic-admin/doctors` directly, and confirm redirect to `/dashboard/patient`.

## Final Review of All 16 Changed Files
- **Security**: `ClinicDoctorCreateView` (`GET` and `POST`) enforces `IsAuthenticated`, `IsClinicAdmin`, and active-clinic resolution; `serialize_clinic_doctor()` omits passwords, hashes, and tokens; `frontend/proxy.ts` guards `/clinic-admin/:path*`; `ClinicAdminShell` verifies role via `getMe()`; `frontend/lib/api/clinic.ts` uses same-origin `apiFetch` with session cookies and CSRF headers.
- **Clinic isolation**: `GET /api/clinic/doctors/` resolves the clinic strictly from `Clinic.objects.filter(admin_user=request.user).first()`, scopes both `summary` aggregates and filtered/paginated `results` to `filter(clinic=clinic)`, and rejects mismatched `clinic_id` / `clinic` query parameters via `_reject_mismatched_clinic_override`.
- **Scope compliance**: Strictly limited to S1-18 (`CLN-02`) Clinic Administrator workspace, doctor roster, and onboarding UI plus the minimal `GET /api/clinic/doctors/` backend extension; Sprint 2 features (`Appointments`, `Clinic settings`, consultation counts, editing/deactivation) remain unimplemented and explicitly labeled `Soon` / `Planned` / `Unavailable`; no migration files added or edited; non-diagnostic clinical boundaries preserved.
- **Unnecessary code & credentials**: No `console.log`, `debugger`, `TODO`/`FIXME`, secrets, `.env` data, model weights, or real patient/mBRSET data found across the 16 files. Minor observation: `CreateClinicDoctorInput` in `frontend/lib/api/clinic.ts` declares optional `city`, `consultation_fee`, `experience_years`, and `bio` fields not yet forwarded by `createClinicDoctor()` or rendered in `OnboardDoctorModal.tsx`.
- **Regressions**: S1-17 `POST /api/clinic/doctors/` behavior, `super-admin`, `doctor`, `pharmacy`, and `patient` routes remain intact; `ClinicDoctorCreateTests` and `ClinicDoctorListTests` pass as part of `82/82` `accounts` tests.

## Decisions and assumptions
- **Figma vs. Backend Design Differences**:
  - Added required `Username` field to the `Onboard a doctor` modal (auto-suggested from work email/name and editable) because `POST /api/clinic/doctors/` requires `username`.
  - Replaced Figma's `"Invited"` badge and `"Invitation expires in 24 hours"` / `"one-time"` copy with `"Pending password change"` (`must_change_password=True`) and `"A password change is required on first login"`, because no invitation-expiry or single-use credential workflow is implemented in S1-17/S1-18.
  - Replaced hardcoded Figma summary figures (`08`, `07`, `01`, `326`, `48`, `82%`) and appointment charts/tables with real database counts and explicit `Unavailable` / `Planned (Sprint 2)` states.
  - Replaced Figma's `Manage ...` action menu with a read-only `View details` modal clearly documenting that editing, deactivation, and invitation resending are unavailable in Sprint 1, and marked `Appointments` and `Clinic settings` sidebar items with `Soon` badges.
  - Replaced `/clinic-admin` `Open master calendar ->` CTA with `Manage doctors ->` because calendar/appointments are out of scope.

## Problems met and how they were fixed
- Caught `react-hooks/set-state-in-effect` ESLint error in `OnboardDoctorModal.tsx`; resolved cleanly by conditionally mounting `OnboardDoctorModal` when `onboardOpen` is true so initial state resets naturally without `setState` in `useEffect`.
- `npm run build` hit transient `EPERM: operation not permitted, mkdir` inside the Windows sandbox; ran `npm run build` outside the sandbox where it succeeded cleanly.
- Initial manual duplicate username test showed a discrepancy on the first attempt; retesting confirmed duplicate username rejection (`400 Bad Request` / `username_taken`), matching the two HTTP `400` responses observed in the browser console. Note: in `ClinicDoctorCreateSerializer.validate()`, `email__iexact` uniqueness is checked before `username`, and `OnboardDoctorModal.tsx` auto-suggests `username` from the email local-part while `usernameEdited` is `false`.

## Open issues / next steps
- Confirm direct protected-route redirection in the browser by navigating directly to `/clinic-admin` and `/clinic-admin/doctors` while signed in as a non-`clinic_admin` user (e.g., `dev_patient` reaching `/dashboard/patient` was verified, but the direct `/clinic-admin` URL test was not confirmed).
- Tablet viewport (`768 × 1024`) manual inspection and multi-page (>10 doctors) pagination UI rendering were not explicitly included in the completed manual browser run (backend pagination is covered by `ClinicDoctorListTests`).
- Sprint 2 tickets will wire appointment/calendar views, consultation metrics, doctor deactivation/editing, and help center/clinic settings pages.
