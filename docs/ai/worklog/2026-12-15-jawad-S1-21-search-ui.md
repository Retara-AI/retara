# S1-21 - Build search page and result cards

- Date: 2026-12-15
- Member: Jawad Ahmad
- AI tool and account: Antigravity IDE (Gemini); additional assistance from ChatGPT
- Branch / PR: `feature/jawad-S1-21-search-ui` / PR #87 (GitHub issue #41, reviewer: `ABDULLAH-CODING-OSS`)

## What I changed

- Implemented responsive doctor and clinic search pages for DISC-01.
- Integrated the frontend with the S1-20 Django search API.
- Added Doctors and Clinics tabs.
- Implemented search by name, city and specialty.
- Added combined filters, pagination and filter reset.
- Created doctor and clinic result cards using API data.
- Added empty-result handling.
- Refined desktop and mobile layouts using the supplied Figma designs.
- **PR #87 Reviewer Revision (`ABDULLAH-CODING-OSS`)**:
  - **Review feedback**: Logging in as a patient redirected to `/dashboard/patient`, which rendered the old placeholder `WorkspaceShell` dashboard instead of the new `PatientShell` search interface (previously only reachable by manually entering `/dashboard/patient/doctors`).
  - **Routing fix**: Added `if (workspace === "patient") { redirect("/dashboard/patient/doctors"); }` in `frontend/app/dashboard/[workspace]/page.tsx` so both post-login `roleToPath("patient")` (`/dashboard/patient`) and direct visits to `/dashboard/patient` redirect server-side to `/dashboard/patient/doctors`, without altering Doctor, Clinic Administrator, Super Admin, or Pharmacy routing.
  - **PatientShell navigation & active-state cleanup**: Updated `frontend/components/patient/PatientShell.tsx` and `frontend/components/patient/PatientShell.module.css` so `Dashboard` (desktop sidebar), `Visit help center`, and mobile `Home`/`Screen`/`Records`/`More` items display explicit Sprint 2 planned-feature notices instead of linking back to `/dashboard/patient` and causing confusing round-trip redirects back to `/dashboard/patient/doctors`. Updated `RetaraLogo` workspace links to `/dashboard/patient/doctors` and kept `Doctors` as the active route (`aria-current="page"`).

## Files touched

- frontend/app/dashboard/[workspace]/page.tsx
- frontend/app/dashboard/patient/doctors/page.tsx
- frontend/components/dashboard/WorkspaceShell.tsx
- frontend/components/patient/ClinicResultCard.tsx
- frontend/components/patient/DoctorResultCard.tsx
- frontend/components/patient/PatientDirectorySearch.tsx
- frontend/components/patient/PatientDirectorySearch.module.css
- frontend/components/patient/PatientShell.tsx
- frontend/components/patient/PatientShell.module.css
- frontend/components/patient/SearchResultCards.module.css
- frontend/lib/api/search.ts
- docs/ai/worklog/2026-12-15-jawad-S1-21-search-ui.md

## How to run and verify

Start PostgreSQL:
- docker compose up -d db
- docker compose ps

Start Django:
- backend\.venv\Scripts\python.exe backend\manage.py runserver 8000

Start frontend from frontend directory:
- npm run dev

Open:
- http://localhost:3000/login
- http://localhost:3000/dashboard/patient/doctors

Technical verification:
- npm run lint: Passed.
- npx tsc --noEmit: Passed.
- npm run build: Passed.
- Static page generation: 22/22 completed.

Manual browser verification:
- Patient login successful.
- Desktop Doctors and Clinics pages verified.
- Mobile layout verified at 440 x 956 viewport.
- 17 active doctors and 7 active clinics displayed.
- Pagination across two doctor result pages verified.
- Name, city, specialty and combined filters tested.
- Empty results and filter reset tested.
- Inactive clinic exclusion confirmed during manual testing.
- Loading skeleton verified successfully.
- API error message and retry button verified.
- Retry and recovery tested successfully.
- Session expiration redirect verified by removing the session cookie.
- Stale result count rendering corrected.
- ESLint, TypeScript and production build passed after the fix.
- Stale result count fix verified successfully.
- Both result counts are hidden during API failures.
- Retry restores the correct clinic results and result count.
- Final ESLint and TypeScript checks passed.

### PR #87 Reviewer Revision Verification
Automated frontend checks (after final revision edits):
- `cd frontend && npm run lint`: passed (exit code `0`).
- `cd frontend && npx next typegen && npx tsc --noEmit`: passed (exit code `0`).
- `cd frontend && npm run build`: passed (`22/22` static pages generated; `/dashboard/[workspace]` dynamic route and `/dashboard/patient/doctors` emitted; initial sandboxed runs hit transient Windows `EPERM mkdir` during static prerendering and succeeded cleanly on `npm run build` outside the sandbox).

Live HTTP / Same-Origin Proxy Checks (against `http://localhost:3000` -> `http://localhost:8000` with PostgreSQL):
- Unauthenticated `GET /dashboard/patient` -> `307` redirect to `/login`; `GET /dashboard/patient/doctors` -> `307` redirect to `/login`; `GET /api/doctors/` -> `401 not_authenticated`.
- Patient login (`dev_patient` via `GET /api/auth/csrf/` + `POST /api/auth/login/`) -> `200 OK` (`role="patient"`).
- Authenticated patient `GET /dashboard/patient` -> `307` redirect to `/dashboard/patient/doctors`; `GET /dashboard/patient/doctors` -> `200 OK` (`Find eye care specialist`).
- Search APIs while authenticated as `dev_patient`:
  - `GET /api/doctors/?page=1` (`200`, `count=20`, `10` results), `GET /api/doctors/?page=2` (`200`, `count=20`, `10` results), `GET /api/doctors/?name=ayesha` (`200`, `count=1`), `GET /api/doctors/?city=lahore&specialty=glaucoma` (`200`, `count=1`).
  - `GET /api/clinics/?page=1` (`200`, `count=7`, `7` results), `GET /api/clinics/?specialty=retina` (`200`, `count=4`), `GET /api/clinics/?city=lahore` (`200`, `count=2`).
- Logout (`POST /api/auth/logout/`) -> `204`; post-logout `GET /api/auth/me/` -> `401` and `GET /dashboard/patient` -> `307` redirect to `/login`.
- Other roles unaffected:
  - `dev_doctor`: `200` login (`role="doctor"`), `GET /dashboard/doctor` -> `307` to `/doctor` (`200`).
  - `dev_clinic`: `200` login (`role="clinic_admin"`), `GET /dashboard/clinic-admin` -> `200`.
  - `dev_superadmin`: `200` login (`role="super_admin"`), `GET /super-admin` -> `200`.
  - `dev_pharmacy`: `200` login (`role="pharmacy_user"`), `GET /dashboard/pharmacy` -> `200`.

Browser automation status after revision:
- Automated Chrome DevTools browser run was blocked (`Could not find DevToolsActivePort` at `C:\Users\Jawad Ahmad\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`), so interactive in-browser clicks for the post-revision `PatientShell` buttons, `Doctors`/`Clinics` tab switching, and login redirect UI transition remain to be confirmed manually in Chrome.

## Decisions and assumptions

- Used existing S1-20 API endpoints.
- Preserved existing database models and migrations.
- Used initials when doctor profile images were unavailable.
- Used API data instead of fabricated ratings or availability.
- Booking functionality remains outside S1-21 scope.
- Figma layouts were adapted to supported API functionality.
- Visual implementation is not claimed to be pixel-perfect.

## Problems met and how they were fixed

- Antigravity AI quota interrupted automated browser testing.
- Continued testing manually using Antigravity IDE and Chrome.
- Browser permission timeout was worked around through manual verification.
- Final frontend lint, TypeScript checks and production build completed successfully.
- On the PR #87 revision, `PatientShell` previously linked `Dashboard`, `Visit help center`, and mobile `Home`/`Screen`/`Records`/`More` items to `/dashboard/patient`, which would have caused confusing round-trip redirects back to `/dashboard/patient/doctors` after redirecting `/dashboard/patient`. Converted those Sprint 2 items to notice buttons and pointed `RetaraLogo` links directly to `/dashboard/patient/doctors`.

## Open issues / next steps

- Perform quick manual Chrome verification of the PR #87 revision (sign in as `dev_patient` to confirm automatic landing on `/dashboard/patient/doctors`, click `Dashboard` and `Visit help center` notices, switch `Doctors`/`Clinics` tabs, and verify no redirect loop).
- Review uncommitted PR #87 revision changes and push to `feature/jawad-S1-21-search-ui` once approved.
