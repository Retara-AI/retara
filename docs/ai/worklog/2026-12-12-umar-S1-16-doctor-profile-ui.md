# RET-34 / S1-16 - Build doctor profile page
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-34-doctor-profile-page` / PR #82

## What I changed
- Created typed Doctor API client `frontend/lib/api/doctors.ts` (`DoctorProfile`, `DoctorAvailabilitySlot`, `UpdateDoctorProfileInput`, `getMyDoctorProfile()`, `updateMyDoctorProfile(...)`) calling `GET` and `PATCH /api/doctors/me/profile/` via `apiFetch` (`credentials: "include"`, `X-CSRFToken`), handling `401`, `403`, `404` (`doctor_profile_not_found`), and `400` (`validation_error`, `invalid_availability`, `overlapping_availability`).
- Extended `frontend/proxy.ts` matcher to guard `/doctor/:path*` and updated `frontend/app/dashboard/[workspace]/page.tsx` so `/dashboard/doctor` redirects seamlessly to `/doctor`.
- Created `frontend/components/doctor/DoctorShell.tsx` and `DoctorShell.module.css`:
  - Enforces `doctor` role guard on the client (`getMe` -> `/login?reason=expired` or `/dashboard/<own-slug>`).
  - Left white sidebar with `retara` logo (`EYE CARE, CONNECTED`), `Doctor workspace` + dynamic `clinic_name`, navigation links (`Dashboard`, `Profile & schedule`, `Consultations`, `Patients`, `Records`, `Settings`), and top bar with breadcrumb, search input, and doctor identity + `Sign out`.
- Created `frontend/components/doctor/DoctorProfileForm.tsx` and `frontend/app/doctor/profile/page.tsx` (`/doctor/profile`):
  - Two-column layout with read-only context (`Clinic`, `Email`, `Username`), editable ERD/API fields (`full_name`, `specialty`, `city`, `consultation_fee`, `license_number`, `experience_years`, `bio`), and `Availability slots` management (`datetime-local` add/remove with client-side end > start and overlap validation, serialized to ISO-8601).
  - Submits `PATCH /api/doctors/me/profile/`, re-hydrates state from the returned `doctor` payload, and displays success/error banners.
- Created `/doctor` (`frontend/app/doctor/page.tsx`) with live profile summary cards and CTA into `/doctor/profile`, plus clean placeholder pages (`/doctor/consultations`, `/doctor/patients`, `/doctor/records`, `/doctor/settings`).

## Files touched
- `frontend/lib/api/doctors.ts` (new)
- `frontend/proxy.ts`
- `frontend/app/dashboard/[workspace]/page.tsx`
- `frontend/components/doctor/DoctorShell.tsx` (new)
- `frontend/components/doctor/DoctorShell.module.css` (new)
- `frontend/components/doctor/DoctorProfileForm.tsx` (new; updated for PR #82 availability persistence fix)
- `backend/accounts/tests.py` (added `test_seeded_dev_doctor_session_login_saves_and_reloads_availability_slots`)
- `frontend/app/doctor/page.tsx` (new)
- `frontend/app/doctor/profile/page.tsx` (new)
- `frontend/app/doctor/consultations/page.tsx` (new)
- `frontend/app/doctor/patients/page.tsx` (new)
- `frontend/app/doctor/records/page.tsx` (new)
- `frontend/app/doctor/settings/page.tsx` (new)
- `docs/ai/worklog/2026-12-12-umar-S1-16-doctor-profile-ui.md` (new)

## How to run and verify
From `frontend/`:
- `npm run lint`: passed (0 errors, 0 warnings).
- `npx next typegen`: passed (`Types generated successfully`).
- `npx tsc --noEmit`: passed (0 errors).
- `npm run build`: passed (`next build` compiled cleanly and emitted `/doctor`, `/doctor/consultations`, `/doctor/patients`, `/doctor/profile`, `/doctor/records`, `/doctor/settings`).

From repo root against PostgreSQL 16 (`retara-db`):
- `backend\.venv\Scripts\python.exe backend\manage.py migrate`: all migrations applied.
- `backend\.venv\Scripts\python.exe backend\manage.py seed_dev_users`: verified `dev_doctor` (`id=3`) and linked `Doctor` (`id=1`, `clinic_id=2`) exist.
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: `Ran 68 tests in 139.537s — OK`, `System check identified no issues (0 silenced).`.
- Live PostgreSQL `APIClient(HTTP_HOST="localhost", enforce_csrf_checks=True)` verification via `manage.py shell`: logged in as `dev_doctor` (`200`), sent `PATCH /api/doctors/me/profile/` with `availability` (`2026-12-20T09:00:00Z` to `2026-12-20T12:00:00Z`), verified row in `availability_slot` (`AvailabilitySlot.objects.filter(doctor__user__username="dev_doctor")` -> `id=1, doctor_id=1`), and confirmed `GET /api/doctors/me/profile/` re-hydrated the saved slot (`200`).

## Decisions and assumptions
- Excluded unbacked Figma scheduling controls (slot duration, buffer minutes, booking window, consultation mode toggles) so the UI strictly adheres to `GET`/`PATCH /api/doctors/me/profile/` and `availability_slot`.
- Redirected `/dashboard/doctor` -> `/doctor` so `dev_doctor` signing in via `/login` lands directly in the Doctor workspace.

## Problems met and how they were fixed
- **PR #82 Availability slots not persisting to PostgreSQL**:
  - **Root cause**: In `frontend/components/doctor/DoctorProfileForm.tsx`, `+ Add availability slot` (`handleAddSlot`) and `Remove` (`handleRemoveSlot`) only updated local React state (`setSlots`) without calling `updateMyDoctorProfile`, and `Save changes` (`handleSubmit`) ignored un-added `newStart`/`newEnd` values if the user clicked `Save changes` without clicking `+ Add availability slot` first.
  - **Fix**: Updated `DoctorProfileForm.tsx` so `+ Add availability slot` and `Remove` immediately persist via `persistAvailabilitySlots(...)` (`PATCH /api/doctors/me/profile/`), and `Save changes` validates and includes any pending `newStart`/`newEnd` slot (`buildCandidateSlotsWithNew()`), clearing inputs and re-hydrating from the API response. Added `DoctorProfileApiTests.test_seeded_dev_doctor_session_login_saves_and_reloads_availability_slots` in `backend/accounts/tests.py`.

## Open issues / next steps
- Wire Sprint 2 consultation queues, patient cases, and health records to `/doctor/consultations`, `/doctor/patients`, and `/doctor/records`.
