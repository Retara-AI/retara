# S2-31 / RET-136 - Doctor profile testing (DISC-02 / RET-101)
- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-S2-31-doctor-profile-tests` / none
- Estimate: 3 hours

## What I changed
Initial `git status --short --branch --untracked-files=all` showed the expected
clean branch. `git log -3` confirmed HEAD/base `64e5f5d` (S2-30 / RET-135)
and its parent `cedb36e` (S2-29 / RET-134). Reviewed AGENTS, project context,
decisions, doctor API, ERD, Sprint 2 report and recent worklogs including both dependencies.

The four existing detail tests already assert the selected ID, exact public payload
(excluding account and license fields), empty optional fields, missing ID, four
inactive cases, anonymous access, Patient and Clinic Administrator access, and
the administrator password gate. They also check other doctors' slots, exact
request-time inclusion, past and ongoing exclusions, ordering, empty schedules
and search retaining past windows. DOC-01 includes active directory filters.

- Added five Django tests: expired persisted session; Doctor, Pharmacy User and
  Super Admin access including first-login rules; populated biography and experience
  with both fees null; tied starts ordered by ID; filtered DISC-01 pagination
  following the next link, selecting page two's profile and rejecting page three.
- Preserved three UTC schedule tests. Added one Asia/Karachi rollover and seconds
  test, plus nine Node tests for detail GET, credentials, cache, signal, invalid IDs,
  response validation, redirects, ordinary 403, 404 vs invalid page, 503/network
  recovery and doctor/clinic search parameters. Used real client functions with
  mocked fetch and navigation. No new dependencies.

## Files touched
Final `git status --short --branch --untracked-files=all`:
```text
## feature/jawad-S2-31-doctor-profile-tests
 M backend/accounts/tests.py
 M frontend/components/patient/schedule.test.mjs
?? docs/ai/worklog/2026-12-22-jawad-S2-31-doctor-profile-tests.md
?? frontend/lib/api/search.test.mjs
```
Test files: 89 + 8 + 94 lines added. No existing tests removed. No production,
model, migration or ERD edits. Nothing staged, committed or pushed.

## How to run and verify
- `docker ps`: retara-db healthy. Django connected to PostgreSQL 16.16.
  MigrationExecutor history consistent, zero planned operations before and after.
  `accounts.0009_patient` remains applied locally and absent from this branch.
- Backend virtual environment: `python manage.py check` (zero issues),
  `migrate --check` and `makemigrations --check --dry-run` passed.
- `python -u manage.py test accounts.tests.DoctorDetailApiTests accounts.tests.DoctorProfileApiTests --verbosity 1`:
  16/16 in 19.428s, then 16/16 in 30.365s after strengthening pagination.
  Previously 11; now nine detail and seven profile/search tests.
- `python -u manage.py test --verbosity 1`: 116/116 in 328.428s (previously 111).
  No Django failures or timeouts. Fictional fixtures in isolated PostgreSQL test
  databases. Django destroyed each database; catalog check confirmed none left.
- Frontend Node 26.13.1: `node --test components/patient/schedule.test.mjs lib/api/search.test.mjs`
  passed 13/13 (3 existing + 10 new). Module-type detection warnings only.
  `npx next typegen`, `npx tsc --noEmit` and `npm run lint` passed.
  Production build passed on rerun (27 static pages and dynamic detail route).
- `git diff --check HEAD` and whitespace checks on new files: no whitespace
  errors. Windows LF/CRLF warnings only.

## Decisions and assumptions
DISC-02 in `Retara-Sprint2.docx` requires specialty, location, fee and availability.
Used Jawad's current Jira numbering. All four criteria verified for scheduled windows:
the Django response and S2-30 real API/browser evidence cover specialty, clinic,
city, decimal fee and upcoming windows. S2-31 Chromium checks used the production
frontend with fictional, mocked session and detail responses on loopback:
`0.00`, `1250.50`, missing fee, singular/plural/missing experience, populated and
whitespace-only biography, empty schedule and booking disclaimer displayed correctly.
20:00:15–20:30:45 UTC on Jan 12 rendered Jan 13, 1:00:15–1:30:45 AM GMT+5.

Reused S2-30 real browser/API checks for search, profile links, missing doctor,
expired login and back navigation, plus its simulated 503 and real retry.
Jawad confirmed page two, retained filters and Windows Narrator in S2-30.
Mobile evidence includes browser emulation. Physical-device testing remains unconfirmed.

## Problems met and how they were fixed
- First `npm run build` failed collecting `/login` without `NEXT_PUBLIC_LANDING_URL`.
  Reran with `http://localhost:3001` scoped to the build process. Restored generated
  `next-env.d.ts` imports. TypeScript passed again. No environment file changes.
- Dropping one connection did not reliably expose the error UI. Keeping the
  mocked detail endpoint disconnected produced the alert. Restoring connectivity
  and clicking Try again loaded doctor 42. Closed temporary tabs and stopped both
  harness runs. No listener remained on 3136. Development data and shared Docker
  service preserved. No product defect reproduced.

## Open issues / next steps
RET-134/RET-137 dependency descriptions and links remain inconsistent as recorded
in S2-29/S2-30. DOC-01 AvailabilitySlot stores scheduled windows; the ERD places
reservation status on APPOINTMENT. Bookability is unknown. No booking or S2-32
management work. Directory state is in memory; reload/new-tab persistence is outside
the verified navigation flow.
