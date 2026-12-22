# S2-30 / RET-135 - Doctor profile view (DISC-02 / RET-101)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-30-doctor-profile-ui` / no PR
- Estimate: 5 hours

## What I changed
Connected DISC-01 doctor cards to `/dashboard/patient/doctors/[doctorId]`.
The page uses the public S2-29 response, the Patient shell and shared `apiFetch`
session handling. It shows practice details, optional bio and read-only scheduled
windows, with loading, missing profile, empty schedule and retry states.
The directory layout keeps filters, tab and pagination in memory during navigation.

## Files touched
- `frontend/app/dashboard/patient/doctors/{layout.tsx,[doctorId]/page.tsx}`
- `frontend/components/patient/{DirectoryContext,PatientDirectorySearch,DoctorResultCard,DoctorDetail}.tsx`
- `frontend/components/patient/DoctorDetail.module.css`
- `frontend/components/patient/schedule.ts`, `frontend/components/patient/schedule.test.mjs`
- `frontend/lib/api/search.ts`
- This worklog.

## How to run and verify
- Initial `git status --short --branch --untracked-files=all`: expected branch, clean.
  `git log -1`: `cedb36e5cd4c395a61def11d7aa7d71fe0fd9c56`, S2-29 / RET-134.
- `docker ps`: retara-db healthy. Django `connection.ensure_connection()`:
  PostgreSQL 16.16. `manage.py test accounts.tests.DoctorDetailApiTests --verbosity 1`:
  four passed in 2.708s using an isolated PostgreSQL test database.
- No test script or frontend runner in package.json. `node --test components/patient/schedule.test.mjs`:
  three passed on Node 26.13.1 (offset conversion, overnight dates, invalid window).
  Node emitted a module-type detection warning. No packages installed.
- Frontend `npm run lint`, `npx tsc --noEmit` after type regeneration and
  `npm run build` passed (27 static pages and dynamic doctor detail route).
  Restored generated `next-env.d.ts` imports to their original paths.
- Real browser/API: temporary headless Chrome harness, Next dev on 3015,
  Django on 8015, isolated PostgreSQL test DB with fictional S2-29 fixtures
  and a Django test-client Patient session. Passed clinic search -> View clinic
  doctors -> Enter on profile link, selected name and all requested fields,
  two upcoming windows with both times and past window omitted, back link with
  clinic filter retained, second doctor and empty schedule, real missing ID 404,
  invalid session redirect to `/login?reason=expired`. No horizontal overflow at
  1440 CSS pixels (desktop) and 390 CSS pixels (mobile emulation).
  Test databases destroyed; development records untouched.
- Simulated failure only: initial browser fetch interception did not reliably
  produce the test error. A temporary WSGI wrapper delayed detail by 1.5 s and
  returned 503. Loading, error and Try again passed; retry used the real API.
  Stopped temporary servers after the checks. No test harness added to the repo.
- `git diff --check HEAD` passed with Windows line-ending warnings.

### Manual verification confirmed by Jawad Ahmad
Jawad reported that all requested manual checks passed using the isolated
S2-30 environment with 14 fictional doctors across two results pages.

| Check | User-confirmed result |
| --- | --- |
| Doctor search and navigation to the selected profile | Passed |
| Correct doctor information | Passed |
| Scheduled windows and empty availability | Passed |
| Back navigation with search filters preserved | Passed |
| Page two restored after returning from a profile | Passed |
| Desktop and mobile layouts | Passed |
| Windows Narrator announcements | Passed |

Mobile coverage includes browser emulation. Physical-device testing was not
confirmed. The Narrator result comes from Jawad's manual verification.

After verification, stopped the temporary Next.js and Django servers and
confirmed no listeners remained on ports 3000, 8000, 3015 or 8015. Removed
the isolated manual test database and temporary test files. The shared
PostgreSQL container and existing development data were left intact.

## Decisions and assumptions
- Used the current Jira numbering from Jawad. Reviewed project context, decisions,
  five newest worklogs including S2-29, `docs/api/doctors.md`, `RetaraERD.pdf`
  and `docs/Sprints/report/Retara-Sprint2.docx` (DISC-02, section 3.3 PID7).
- [Figma](https://www.figma.com/design/erkMHioHvRv4GtiHxXVbf6/Untitled?node-id=0-1):
  frames 12 Find a specialist, 13 Book consultation and 34 Mobile Doctors.
  PID7 depicts booking. No standalone profile frame found. Jawad approved
  adapting the Patient workspace and PID7 styling for a read-only page.
- Match DISC-01: show the decimal fee as supplied. The API specifies no currency;
  the booking mockup's symbol was not adopted. Convert offset timestamps to browser
  local time with en-US formatting and show the zone. Django's server setting does
  not establish a patient display zone.
- S2-29 records conflicting Jira dependency descriptions/links for RET-134 and
  RET-137. DOC-01 already supplies scheduled windows. Umar's S2-32 covers changes
  to the schedule. The ERD places reservation status on APPOINTMENT. Detail returns
  upcoming starts as of request time without checking reservations. Search can still
  preview past windows. No booking, slot management or backend changes.

## Problems met and how they were fixed
- Initial `npx tsc --noEmit` failed on a stale generated PAT-01 page reference.
  `npx next typegen` regenerated route types; TypeScript passed on rerun.

## Open issues / next steps
- Review shared directory files when integrating concurrent changes. Reloading a
  profile or opening it in another tab starts a new in-memory search context.
- Broad regression belongs to S2-31.
