# Patient Profile UI Refinement - Redesigned Patient Profile layout
- Date: 2026-12-23
- Member: Jawad Ahmad
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/jawad-patient-profile-ui-refinement` / not committed or pushed yet

## What I changed
- Redesigned `/dashboard/patient/profile` (`PatientProfilePage.tsx` and `PatientProfilePage.module.css`) to match the approved reference screenshot and follow Retara design tokens and `DoctorProfileForm` conventions (directly editable form with always-visible `Save changes` button, loading skeleton, dismissible confirmation/notice banners, and accessible error handling).
- Separated the form into two distinct cards with header hairlines:
  - **Personal information**: full-width `Full name`, 2-column `Gender` dropdown (`Select gender` placeholder) and `Date of birth` picker (native `type="date"` with clickable calendar icon and right chevron), and half-width read-only `Age` `<output>` field (`Calculated automatically` when empty).
  - **Contact information**: full-width `Phone number` and `City` inputs.
- Added `calculateAge(dateOfBirth, today)` in `frontend/components/patient/profileForm.ts` mirroring Django's `Patient.age` formula (completed years on `Asia/Karachi` local date, strict `YYYY-MM-DD` and calendar validation, rejecting future dates) so `Age` updates live in the UI while remaining read-only and excluded from `PATCH` payloads.
- Added a subtle contextual `Cancel` button that appears beside `Save changes` only when unsaved edits exist, preserving discard functionality while keeping the clean default layout from the reference screenshot.
- Handled no-op saves cleanly (`"No changes to save."` info banner without sending an empty `PATCH`), plus inline field errors, focus-on-first-invalid-field, and `badInput` handling on partial date entries.
- Left backend APIs, database models, authentication, Doctor Profile, `PatientShell`, and `lib/api/patients.ts` completely untouched.

## Files touched
- `frontend/components/patient/PatientProfilePage.tsx`
- `frontend/components/patient/PatientProfilePage.module.css`
- `frontend/components/patient/profileForm.ts`
- `frontend/components/patient/profileForm.test.mjs`
- `docs/ai/worklog/2026-12-23-jawad-patient-profile-ui-refinement.md` (new)

## How to run and verify
From `frontend/`:
- `node --test components/patient/profileForm.test.mjs lib/api/patients.test.mjs`: **`12/12` passed** (`0` failed, `0` skipped, `593.9ms`; includes new `calculateAge` unit test covering birthday today/tomorrow, leap day `2000-02-29`, age `0`, future dates, invalid calendar dates, and non-ISO strings).
- `npm run lint`: passed (`0` errors, `0` warnings) before and after visual polish.
- `npx next typegen`: passed (`Types generated successfully`).
- `npx tsc --noEmit`: passed (`0` errors).
- `$env:NEXT_PUBLIC_LANDING_URL="http://localhost:3001"; npm run build`: passed (`28/28` routes emitted, including `/dashboard/patient/profile`). Restored generated `frontend/next-env.d.ts` afterward.
- Headless Chrome (CDP) against the real production Next.js build (`127.0.0.1:3100`) with mocked `/api/auth/me/`, `/api/auth/csrf/`, and `/api/patients/me/profile/` responses:
  - Verified empty state (`Select gender`, `Select date`, `Calculated automatically`, only `Save changes` visible).
  - Verified loaded existing profile (`Example Patient`, `Female`, `04/18/2000`, `26 years`, `+92 300 1234567`, `Lahore`).
  - Verified live age calculation (birthday today -> `31 years`, birthday tomorrow -> `30 years`, future date -> `Calculated automatically`) and `Cancel` discarding unsaved edits.
  - Verified inline validation errors for blank name, invalid phone, and future DOB with zero `PATCH` sent.
  - Verified partial `PATCH` payload sent only changed editable fields (`{"date_of_birth":"1998-06-15","city":"Islamabad"}`, excluding `age`), success banner (`"Profile saved."`), and updated age (`28 years`).
  - Verified responsive layouts with zero horizontal overflow at `1280x900` (2-column Gender/DOB, half-width Age), `768x1024`, `390x844` (stacked 1-column, full-width Save button), and `320x720`.
  - Verified `0` console errors and `0` page errors.
  - Visually inspected desktop, tablet, and mobile screenshots; caught and fixed the Date of birth right chevron being obscured behind the input (`z-index: 2`), then re-ran lint, build, Chrome checks, and screenshot inspection.

## Decisions and assumptions
- Followed the reference screenshot directly by removing the separate View -> Edit toggle and displaying both cards directly editable with a right-aligned `Save changes` button (consistent with `DoctorProfileForm.tsx`).
- Omitted the mockup disclaimer (`"Design preview only — no information is submitted or saved."`) because the form submits and saves real profile data.
- Retained `PatientProfilePage.tsx`'s strict Unicode length validation in `prepareProfile` instead of adding HTML `maxLength`, so existing validation behavior and error messages remain exact.
- Used `calculateAge` strictly for live UI preview; `prepareProfile` continues to exclude `age` from `PATCH` payloads, and when the draft date matches the saved date the server's `profile.age` is displayed directly.
- Displayed `Select gender` as the label for empty gender (`""`) to match the screenshot without modifying `frontend/lib/api/patients.ts`.

## Problems met and how they were fixed
- First screenshot inspection showed the Date of birth right chevron icon hidden behind `.dateInput` (`z-index: 1`). Added `z-index: 2` to `.chevronIcon` (`pointer-events: none` already set), widened `.page` from `860px` to `920px` for balanced desktop proportions, rebuilt, and confirmed the chevron rendered crisply in both empty and populated states.
- Initial headless Chrome run timed out waiting on `/dashboard/patient/profile` because `frontend/proxy.ts` redirects requests without a `sessionid` cookie. Set a mock `sessionid` cookie via CDP before navigating.
- First sandboxed run could not reach `127.0.0.1:3100` from Node `fetch`; reran the local verification script outside the sandbox and stopped both Next.js and Chrome cleanly afterward.

## Open issues / next steps
- Headless Chrome verification used mocked API responses against the production Next.js build; live end-to-end verification against Django + PostgreSQL (including browser refresh persistence, real CSRF handling, and physical mobile date-picker/keyboard behavior) remains for manual testing before committing/opening a PR.
- No changes committed or pushed yet pending Jawad's approval.
