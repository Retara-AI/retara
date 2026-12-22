# TC-DISC-02 - Doctor Profile Test Cases (DISC-02 / RET-101)

- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-TC-DISC-02-doctor-profile-test-cases` / none
- Base commit: `1984779`
- Estimate: 2 hours

## What I changed

Created a 42-case matrix following TC-AUTH-03 and D-06. It separates automated assertions, real API browser checks, simulated responses, Jawad's manual confirmations and pending work. Recorded outcomes: **41 Pass, 0 Fail, 1 Pending**. No new application executions.

| DISC-02 criterion | Case suffixes | Evidence |
|---|---|---|
| Specialty | 001, 029, 030 | Selected ID, public profile and browser display |
| Location and clinic | 001, 006, 030 | Doctor city, linked clinic and visibility |
| Consultation fee | 001, 003, 030, 032 | Decimal aliases, zero and missing display |
| Scheduled availability | 010–015, 025–028, 030, 031, 034 | Cutoff, ordering, isolation, time conversion, empty state and disclaimer |

## Files touched

- [TC-DISC-02 test case table](../../Member%20Reports/Jawad%20Reports/Sprint2/testcases/TC-DISC-02-jawad-doctor-profile-test-cases.md) (new)
- `docs/ai/worklog/2026-12-22-jawad-TC-DISC-02-doctor-profile-test-cases.md` (new)

## How to run and verify

- `git status --short --branch --untracked-files=all` initially clean. `git remote get-url origin` confirmed Retara-AI/retara. `git log -4 --format='%h %p %s'` confirmed the direct parent chain: SD-DISC-02 `1984779`, S2-31 / RET-136 `8c9f11e`, S2-30 / RET-135 `64e5f5d`, S2-29 / RET-134 `cedb36e`.
- Read repository instructions, project context, architecture, decisions, doctor API, five newest worklogs, Sprint 2 DOCX requirements, ERD, both test case precedents and [SD-DISC-02](../../Member%20Reports/Jawad%20Reports/Sprint2/diagrams/SD-DISC-02-doctor-profile-sequence.md). Compared the matrix with Django views, serializer, model and tests, the Patient route, directory, profile, client, formatter and Node tests.
- From the repository root, parse both Markdown files with Python and Mistune's table plugin. Compare the ten matrix headers with TC-AUTH-03, check all cells, sequential IDs 001–042, status counts and four acceptance rows. Resolve relative links after URL decoding. Compare references with Python AST methods and Node titles including the three parameterized HTTP cases. All nine detail methods and 13 Node titles matched.
- `git diff --check HEAD` plus `git diff --no-index --check -- /dev/null <path>` for each new file: no whitespace errors. Final `git status --short --branch --untracked-files=all` shows only the two new files above, unstaged.

## Decisions and assumptions

- [S2-31](2026-12-22-jawad-S2-31-doctor-profile-tests.md) recorded 9/9 detail within 16/16 focused Django, 116/116 full Django and 13/13 Node.js passed. These historical suites overlap. A matrix row represents one scenario, which can use several assertions or evidence sources.
- [S2-30](2026-12-22-jawad-S2-30-doctor-profile-ui.md) supplies the real API, delayed 503 with real retry, Enter key, responsive layout and manual results. S2-31 supplies mocked display and network recovery checks. No additional application testing or dependency installation.

## Problems met and how they were fixed

- `git rev-parse --short origin/main` returned `49aab7d`; `git ls-remote origin refs/heads/main` returned `32961d3`. Preserved the requested stack without updating refs or integrating main.
- The planning report uses earlier task numbers. [S2-29](2026-12-22-jawad-S2-29-doctor-detail-api.md) and later logs record conflicting RET-134 and RET-137 dependency descriptions and relationships without exact Jira link directions. Used the current ticket IDs and Jawad's approval to reuse Sprint 1 DOC-01 `AvailabilitySlot`. Reservation status belongs to `APPOINTMENT` in the ERD. Detail does not check reservations. Scheduled availability cannot guarantee bookability.

## Open issues / next steps

Physical-device testing remains pending (042). Keyboard evidence covers Enter; Jawad confirmed Windows Narrator announcements without a per-state transcript. Additional execution requires approval. Search behavior remains unchanged; in-app state resets on full reload or in a new tab. Booking and S2-32 slot management remain outside scope. No staging, commit, push, merge, rebase or cherry-pick.
