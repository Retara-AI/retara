# S2-27 - Patient Profile Page (PAT-01 / RET-100)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-27-patient-profile-ui` / local review
- Estimate: 5 hours

## What I changed

Started clean at `b0ae12d`, which includes the S2-26 API (PR #109).
The patient workspace already fetched the account name, with Settings and More
placeholders. No patient profile route, client or settings page existed.
Added `/dashboard/patient/profile`, a desktop Profile item and a link on
the account name at both screen sizes. Settings and More remain in place.

The guarded page loads `GET /api/patients/me/profile/` through `apiFetch`.
The first `PATCH` creates the profile; later edits send only changed fields.
The same-origin proxy, session, CSRF and 401/AUTH-11 redirects are unchanged.
Display server age and update the workspace name from the successful response.
Handle loading, retry, cancel, saving, success, 400 field errors, permission
denial and network failures. Only the five editable fields can enter the patch.

## Files touched

- `frontend/app/dashboard/patient/profile/page.tsx`
- `frontend/components/patient/PatientShell.tsx` and `PatientShell.module.css`
- `frontend/components/patient/PatientProfilePage.tsx` and `PatientProfilePage.module.css`
- `frontend/components/patient/profileForm.ts` and `profileForm.test.mjs`
- `frontend/lib/api/patients.ts`
- This worklog

## How to run and verify

- `docker ps`: healthy `retara-db`. Django connected to PostgreSQL at
  `localhost:5432`; `showmigrations accounts` through `[X] 0009_patient`,
  `migrate --check` passed. No migrations run.
- `backend/`: `.venv\Scripts\python manage.py test accounts.test_patient_profile accounts.tests.RoleAccessTests accounts.tests.ForcedPasswordChangeTests accounts.tests.CsrfTrustedOriginTests --noinput`:
  23 passed; isolated test database destroyed.
- `frontend/`: `node --test components/patient/profileForm.test.mjs`:
  3 passed on Node 26 (module type warning). `npx tsc --noEmit`, `npm run lint`
  and `npm run build` passed. Build used process-only
  `NEXT_PUBLIC_LANDING_URL=http://localhost:3001` and listed the profile route.
- Real Next.js on port 3000 returned 401 for signed-out profile GET. Headless
  Chrome with a disposable fictional Patient and a Django-created session
  verified signed-out page redirect, desktop navigation, initial account name
  without a profile row, Enter to edit, blank name, bad phone and future date
  errors, first save, age, success notice, header name and dashboard greeting.
  Verified mobile navigation, cancel, offline draft retention, retry, city-only
  edit and refresh persistence. Checked the saved city directly in PostgreSQL.
  Checked horizontal fit and header control separation at 320, 360, 390, 391,
  430, 820, 900 and 1360 CSS pixels. Removed test session, profile and user.

### Manual UI verification by Jawad Ahmad

Jawad performed the following checks and confirmed all ten passed:

- Signed in as a Patient, navigated to Profile and confirmed the initial
  profile details loaded correctly.
- Created the profile, verified the age calculated from the date of birth
  and confirmed the updated name appeared in the workspace header.
- Edited part of the profile without changing the remaining fields and
  confirmed the saved details persisted after refreshing the page.
- Verified that an invalid phone number triggered a validation error and
  that Cancel discarded unsaved changes.

## Decisions and assumptions

Used current S2-27 numbering. The older Sprint 2 report lists the page as
S2-22. The report includes PID5 patient dashboard; the linked Figma profile
frame was unavailable. Jawad chose separate Profile navigation. Reused the
patient dashboard header/card/buttons and doctor workspace form styles.
The narrow header uses the Retara icon alone. Followed the current DBML and
API for `User.full_name`, optional fields and the read-only age. Date checks
use Django's Asia/Karachi day. A changed birth date updates age on save.

## Problems met and how they were fixed

Cached ChromeDriver 148 was incompatible with Chrome 159. Used Chrome's
DevTools protocol in a temporary local script. No dependencies were added.
Reverted generated Next.js type reference changes after the build.

## Open issues / next steps

Coordinate `PatientShell` edits with parallel workspace changes and recheck
the API if PR #109 changes. S2-28 owns detailed regression coverage.
Manual checks for clearing optional fields and physical-device testing of
the date picker and keyboard remain unconfirmed.
Headless Chrome checks used emulated widths and a prepared session; 400/403 responses
were covered by Django tests, not separately induced in the UI.
