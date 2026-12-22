# SD-DISC-02 - Doctor Profile View Sequence Diagrams (DISC-02 / RET-101)

- Date: 2026-12-22
- Member: Jawad Ahmad
- AI tool and account: OpenCode (GPT-6.3 Astra)
- Branch / PR: `feature/jawad-SD-DISC-02-doctor-profile-sequence` / none
- Base commit: `8c9f11e`
- Estimate: 2 hours

## What I changed

Created three numbered Mermaid figures using Jawad's SD-AUTH-03 Markdown conventions. Added the story, participant glossary, captions, alternative paths, evidence references and limitations.

1. DISC-01 discovery: filters, active records, pagination, selected card ID and return to refreshed results.
2. DISC-02 retrieval: workspace guard, authenticated detail GET, joined profile, filtered slot prefetch, public serialization, local display and empty schedule.
3. Exceptions: missing cookie, expired session, password and role redirects, unavailable profile, network/server failures, loading, retry and return navigation.

## Files touched

- `docs/Member Reports/Jawad Reports/Sprint2/diagrams/SD-DISC-02-doctor-profile-sequence.md`
- `docs/ai/worklog/2026-12-22-jawad-SD-DISC-02-doctor-profile-sequence.md`

## How to run and verify

- Initial `git status --short --branch`: clean on the requested branch. `git log -3 --format='%h %p %s' --name-only` confirmed HEAD `8c9f11e` (S2-31 / RET-136), parent `64e5f5d` (S2-30 / RET-135), then `cedb36e` (S2-29 / RET-134).
- Reviewed root, backend and frontend `AGENTS.md`, `docs/ai/{PROJECT_CONTEXT,ARCHITECTURE,DECISIONS}.md`, `docs/api/doctors.md`, the worklog template, SD-AUTH-03 document and worklog, and the five newest logs (S2-31, S2-30, S2-29, RET-150 and TC-AUTH-03).
- Read DISC-02 and PID7 references in `docs/Sprints/report/Retara-Sprint2.docx` via DOCX XML and the relevant entities in `docs/Sprints/diagrams/RetaraERD.pdf` via pypdf. Used current Jira task numbers from the commits and worklogs.
- Checked `backend/config/{urls,settings}.py` and `backend/accounts/{urls,authentication,permissions,models,views,serializers,tests}.py` for routing, authentication, permissions, visibility, pagination, schedule ordering, payload and test assertions.
- Checked `frontend/{next.config,proxy}.ts`, `app/dashboard/patient/doctors/{layout,page,[doctorId]/page}.tsx`, `components/patient/{PatientShell,DirectoryContext,PatientDirectorySearch,DoctorResultCard,DoctorDetail}.tsx`, `schedule.ts`, `schedule.test.mjs`, `lib/api/{auth,search,doctors}.ts` and `lib/api/search.test.mjs` under `frontend/`. The directory uses `search.ts`; `doctors.ts` serves self-profile editing.
- Extracted each fenced block and ran `mermaid.parse` and `mermaid.render` using an existing local Mermaid bundle in headless Chrome. All three passed. Inspected temporary PNG captures for readable labels, message direction, numbering, branches and captions against the source. Final figures contain 23, 23 and 33 numbered messages. No render artifacts in the repository.
- Parsed Markdown with Mistune's table plugin: four tables, three Mermaid blocks and 21 local links in the diagram document. All targets resolved. Compared 21 named test references with Django AST method names and Node test titles, expanding the three parameterized redirect cases. All matched, including all nine detail tests.
- Final Git summary: `git status --short --branch --untracked-files=all` shows only the two paths above as `??`. `git diff --stat HEAD` is empty; two new Markdown files, no tracked or staged changes. `git diff --check HEAD` and separate whitespace checks on both untracked files passed.

## Decisions and assumptions

Figure 1 follows a signed-in Patient. Figure 3 uses Viewer for attempts by other roles. The shell checks `me` before mounting the detail request. A missing dashboard cookie leads to `/login`; an API `401` leads to `/login?reason=expired`. D-016 exempts the Patient and Super Admin from the password gate.

| Acceptance criterion | Trace to Figure 2 and recorded evidence |
|---|---|
| Specialty | `specialty` under the name; selected public profile test and S2-30 browser check. |
| Location | `clinic_name` and doctor `city`; selected public profile test and S2-30 browser check. |
| Fee | Two-decimal `consultation_fee` or “Not listed”; populated and null Django cases plus S2-31 mocked display checks. |
| Availability | Upcoming starts ordered by start then ID, empty state and browser-local ranges; Django cutoff and tie tests, Node schedule tests and S2-30/S2-31 display evidence. |

S2-31 recorded **9/9 doctor detail**, **16/16 focused Django**, **116/116 full Django regression** and **13/13 frontend** passed. The nine are included in the focused total. This documentation task ran no application regression or manual UI tests. Earlier mocked browser checks and user-confirmed navigation are attributed to their worklogs.

## Problems met and how they were fixed

- `mmdc` was unavailable. Reused local `mermaid.js` and Chrome without installing dependencies. Shortened Figure 3 labels and repeated rendering on a white background for contrast.
- The S2-29 to S2-31 logs report inconsistent RET-134/RET-137 descriptions and linked dependencies. Exact Jira link directions were unavailable in the checkout. Recorded Jawad's decision to read DOC-01 `AvailabilitySlot` independently of S2-32. The ERD places reservation status on `APPOINTMENT`; the detail query never checks reservations. Scheduled windows cannot guarantee bookability.

## Open issues / next steps

Await Jawad's review. Directory state lasts only while the shared layout persists. No TC-DISC-02, booking, payment or slot management work. No staging, commit, push, merge, rebase or cherry-pick.
