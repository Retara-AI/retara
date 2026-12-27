# RET-138 / S2-33 - Build slot management UI in doctor workspace
- Date: 2026-12-23
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feat/RET-138-doctor-slot-management-ui` / PR not opened yet

## What I changed
- Extended `frontend/lib/api/doctors.ts`:
  - Added `"slot_not_found"` to `DoctorErrorCode`.
  - Added `SlotMutationInput`, `DoctorSlotsListResult`, `DoctorSlotResult`, `DeleteSlotResult`, and typed helpers `listMyDoctorSlots()` (`GET /api/doctors/me/slots/`), `createMyDoctorSlot()` (`POST /api/doctors/me/slots/`), `updateMyDoctorSlot()` (`PATCH /api/doctors/me/slots/<slot_id>/`), and `deleteMyDoctorSlot()` (`DELETE /api/doctors/me/slots/<slot_id>/`), all using `apiFetch` (`credentials: "include"`, `X-CSRFToken` on mutations).
- Added a dedicated `/doctor/availability` route (`frontend/app/doctor/availability/page.tsx`) and linked `"Availability slots"` in `frontend/components/doctor/DoctorShell.tsx` (protected by `frontend/proxy.ts` `/doctor/:path*` and `DoctorShell` role guard).
- Built `frontend/components/doctor/DoctorAvailabilityManager.tsx` using Retara design tokens and `frontend/components/doctor/DoctorShell.module.css`:
  - **List view**: fetches and sorts slots chronologically (`slot_start`, then `id`), with loading skeleton, empty state, and error + `Retry` button.
  - **Add slot form**: Date + Start time + End time inputs converted to ISO-8601 timestamps, client-side `end > start` validation, and server error display (`invalid_availability`, `overlapping_availability`).
  - **Edit slot**: inline `Edit` mode per slot with Date/Start/End inputs, `Save changes`, and `Cancel` calling `PATCH /api/doctors/me/slots/<slot_id>/`.
  - **Remove slot**: inline `Remove` -> `Confirm remove` / `Cancel` (no native `window.confirm`) calling `DELETE /api/doctors/me/slots/<slot_id>/`.
- Left `backend/` completely untouched.

## Files touched
- `frontend/lib/api/doctors.ts`
- `frontend/components/doctor/DoctorShell.tsx`
- `frontend/components/doctor/DoctorShell.module.css`
- `frontend/components/doctor/DoctorAvailabilityManager.tsx` (new)
- `frontend/app/doctor/availability/page.tsx` (new)
- `docs/ai/worklog/2026-12-23-umar-RET-138-doctor-slot-management-ui.md` (new)

## How to run and verify
From `frontend/`:
- `npm run lint`: passed (`0` errors, `0` warnings).
- `npx next typegen`: passed (`Types generated successfully`).
- `npx tsc --noEmit`: passed (`0` errors).
- `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build`: passed (`29/29` routes emitted, including `/doctor/availability`).

## Decisions and assumptions
- Placed the dedicated slot management UI at `/doctor/availability` (matching existing `/doctor/*` workspace routes where `/dashboard/doctor` redirects to `/doctor`) instead of overloading `DoctorProfileForm.tsx` (`/doctor/profile`), keeping `DoctorProfileForm.tsx` backward-compatible while giving doctors a dedicated `DOC-07` page.

## Problems met and how they were fixed
- None; lint, typegen, TypeScript, and Next.js production build all passed on the first run.

## Open issues / next steps
- Test `/doctor/availability` interactively against the running `RET-137` backend and add automated tests in `RET-139`.

## PR Review Follow-Up (2026-12-27)
- **Client-side validation & helper text (`DoctorAvailabilityManager.tsx`)**:
  - Added `min={todayDate}` on date inputs and `min={date === todayDate ? currentTime : undefined}` / `min={startTime}` on time inputs for both Add and Inline Edit forms.
  - Added helper text stating slots must start in the future and be at least 45 minutes long.
  - Enforced `start > now` (`"Start time must be in the future."`) and `end - start >= 45 min` (`"Each availability slot must be at least 45 minutes long."`) in `buildIsoRange()` on both Add and Inline Edit.
- **UI polish (`DoctorAvailabilityManager.tsx` & `DoctorShell.module.css`)**:
  - Added duration badges (`45 min`, `1 hr`, `1 hr 30 min`) and `Upcoming` / `Past` status badges on each slot card using pure `nowMs` state (`react-hooks/purity` compliant).
- **Sidebar navigation (`DoctorShell.tsx`)**:
  - Renamed `"Profile & schedule"` to `"Profile"` (removing Schedule) and moved `"Profile"` to the end of `NAV_ITEMS` so `"Availability slots"` sits directly above `"Profile"`.
- **Verification (`frontend/`)**:
  - `npm run lint`: passed (`0` errors, `0` warnings).
  - `npx next typegen`: passed (`Types generated successfully`).
  - `npx tsc --noEmit`: passed (`0` errors).
  - `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build`: passed (`29/29` routes emitted).
- **Duplicate Legacy Widget Removal (`/doctor/profile`)**:
  - Removed the legacy inline availability add/remove widget, unused slot state/handlers, and `availability` payload submission from `frontend/components/doctor/DoctorProfileForm.tsx` (and updated `frontend/app/doctor/profile/page.tsx` metadata).
  - Updated `/doctor/profile` heading/subtitle to `"Doctor profile"` / `"Manage your clinical profile and consultation fee."` and replaced the right-hand slot editor with a summary card + `"Manage availability slots →"` link to `/doctor/availability`.
  - Re-ran `npm run lint`, `npx next typegen`, `npx tsc --noEmit`, and `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build`: all passed (`0` errors, `29/29` routes).
