# TC-DISC-02: Doctor Profile Test Case Table (DISC-02 / RET-101)

- **Ticket**: `TC-DISC-02`
- **Parent story**: `DISC-02` (`RET-101`), Sprint 2
- **Author**: Jawad Ahmad
- **Date / estimate**: 2026-12-22 / 2 hours
- **Branch**: `feature/jawad-TC-DISC-02-doctor-profile-test-cases`
- **Base commit reviewed**: `1984779`
- **Scope**: Documentation only. Read-only doctor discovery using fictional fixtures.

**Story** ([Sprint 2 requirements](../../../../Sprints/report/Retara-Sprint2.docx)): “As a patient, I want to view a detailed doctor profile so that I can decide whom to book.”

**Result:** All four profile criteria have recorded API and browser evidence. Of 42 scenarios, 41 passed and one awaits physical-device verification. Scheduled availability does not guarantee bookability.

---

## 1. Evidence Basis and Status Legend

| Marker | Evidence and environment |
|---|---|
| `[A]` | S2-31 automated tests. Django used isolated PostgreSQL databases. Node.js 26.13.1 ran the client with mocked fetch/navigation and the formatter with controlled time zones. |
| `[R]` | S2-30 headless Chrome, Next.js and the real Django API with an isolated PostgreSQL database and a Patient session. |
| `[B]` | Simulated browser conditions: S2-30 delayed 503 or S2-31 Chromium with mocked session and detail endpoints. |
| `[M]` | Jawad Ahmad's manual confirmation in S2-30, using 14 fictional doctors across two pages. |
| `[X]` | No confirmed execution for this scenario. |

**Pass** requires a recorded result matching the expectation at the stated layer. **Fail** means a recorded mismatch. **Pending** means execution remains unconfirmed. Source review and diagrams explain behavior but cannot establish a pass. No application tests were run for this document.

### Execution references

- [S2-29 / RET-134](../../../../ai/worklog/2026-12-22-jawad-S2-29-doctor-detail-api.md) (`cedb36e`): [API contract](../../../../api/doctors.md), [directory views](../../../../../backend/accounts/views.py) and [public serializer](../../../../../backend/accounts/serializers.py).
- [S2-30 / RET-135](../../../../ai/worklog/2026-12-22-jawad-S2-30-doctor-profile-ui.md) (`64e5f5d`): real API, simulated failure and manual checks. See [profile](../../../../../frontend/components/patient/DoctorDetail.tsx), [card](../../../../../frontend/components/patient/DoctorResultCard.tsx) and [directory context](../../../../../frontend/components/patient/DirectoryContext.tsx).
- [S2-31 / RET-136](../../../../ai/worklog/2026-12-22-jawad-S2-31-doctor-profile-tests.md) (`8c9f11e`): historical **9/9 detail** within **16/16 focused Django** (`DoctorDetailApiTests` and `DoctorProfileApiTests`), **116/116 full Django regression**, **13/13 Node.js**. Suite totals overlap. The same log records mocked Chromium display and recovery checks.
- [SD-DISC-02](../diagrams/SD-DISC-02-doctor-profile-sequence.md) (`1984779`): Figure 1 traces search and return, Figure 2 retrieval and display, Figure 3 errors and recovery.

Cases 001–015 cite methods of [DoctorDetailApiTests](../../../../../backend/accounts/tests.py). Cases 016–024 cite [client test titles](../../../../../frontend/lib/api/search.test.mjs), including three expanded parameterized titles. Cases 025–028 cite [schedule test titles](../../../../../frontend/components/patient/schedule.test.mjs). A single test can verify multiple scenarios.

## 2. Coverage Summary

| Area | Test Case IDs | Coverage Result |
|---|---|---|
| Profile API and access | `001`–`009` | 9 Pass: selection, public fields, visibility, sessions and roles. |
| Scheduled windows | `010`–`015` | 6 Pass: cutoff, ordering, isolation, empty results and search compatibility. |
| Directory client | `016`–`024` | 9 Pass: requests, validation, errors, recovery and filter parameters. |
| Local time | `025`–`028` | 4 Pass: offsets, midnight, invalid timestamps and next-day conversion. |
| Filtered selection | `029` | 1 Pass: paginated search to detail via the API. |
| Browser and manual checks | `030`–`042` | 12 Pass, 1 Pending: navigation, display, recovery, accessibility and layouts. |
| **Total** | **42 test cases** | **41 Pass, 0 Fail, 1 Pending** |

*Table 1: TC-DISC-02 coverage summary. Short IDs use the prefix `TC-DISC-02-`.*

## 3. Doctor Profile Test Case Matrix

Unless specified, use a signed-in Patient and an active doctor, doctor account, clinic and Clinic Administrator account. **GET detail** means `GET /api/doctors/{doctor_id}/` using the doctor's profile ID. Inputs appear in Preconditions and Test Steps. `T` is the server cutoff captured for the request.

| Test Case ID | Requirement | Test Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Test Type | Status | Evidence or Test Reference |
|---|---|---|---|---|---|---|---|---|---|
| `TC-DISC-02-001` | DISC-02 specialty, location, fee | Select one of two doctors | Dr. Example, Retina, Lahore, Example Eye Clinic, fee 1250.50 | 1. GET detail by selected ID.<br>2. Compare the `doctor` object with the fixture. | 200; ID, name, specialty, city, clinic ID/name and active flag match. Both fee fields are `"1250.50"`. | [A] Exact response matched, including empty `bio` and null `experience_years`. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows` |
| `TC-DISC-02-002` | DISC-02 privacy | Exclude private fields | Linked account and stored license number | 1. GET detail.<br>2. Compare all keys with the public contract. | No `user_id`, username, email, license number or other private fields. | [A] Full JSON equality excluded extra keys. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows` |
| `TC-DISC-02-003` | DISC-02 optional fields | Biography and experience without a fee | Second doctor, “Example specialist biography.”, 8 years, fee unset | 1. GET second ID.<br>2. Inspect text, years and fee aliases. | 200; biography and 8 preserved; `consultation_fee` and `fee` both null. | [A] Text, years and both nulls matched. | Automated | Pass | `test_biography_experience_and_unset_fee` |
| `TC-DISC-02-004` | DISC-02 visibility | Nonexistent profile | ID 0 absent; direct API client | 1. GET `/api/doctors/0/`.<br>2. Inspect status and code. | 404 `doctor_profile_not_found`. | [A] Missing ID returned the expected 404 code. | Automated | Pass | `test_missing_and_inactive_profiles_are_indistinguishable` |
| `TC-DISC-02-005` | DISC-02 visibility | Inactive doctor or linked account | Missing response from 004 | 1. Disable Doctor, GET detail, restore.<br>2. Repeat for the doctor's user account. | Each 404 body equals the missing response. | [A] Both subtests matched the missing body and status. | Automated | Pass | `test_missing_and_inactive_profiles_are_indistinguishable` |
| `TC-DISC-02-006` | DISC-02 visibility | Inactive clinic or administrator | Missing response from 004 | 1. Disable Clinic, GET detail, restore.<br>2. Repeat for the Clinic Administrator account. | Each 404 body equals the missing response. | [A] Both clinic-side subtests matched. | Automated | Pass | `test_missing_and_inactive_profiles_are_indistinguishable` |
| `TC-DISC-02-007` | D-004 | Missing or expired API session | Anonymous client and persisted Patient session | 1. GET detail anonymously.<br>2. Backdate session expiry by one minute and GET again. | Both requests return 401 `not_authenticated`. | [A] Both status and code matched in each case. | Automated | Pass | `test_directory_access_rules`, `test_expired_session_cannot_read_detail` |
| `TC-DISC-02-008` | DISC-02 access | Directory read across roles | Patient, Clinic Administrator, Doctor, Pharmacy User, Super Admin; no outstanding required change | 1. Authenticate each viewer.<br>2. GET the same visible ID. | All five roles receive 200 from the API. | [A] All five received 200 across the three methods. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows`, `test_directory_access_rules`, `test_remaining_directory_roles_and_first_login_gate` |
| `TC-DISC-02-009` | D-016 | First-login gate | Set `must_change_password` for Clinic Administrator, Doctor, Pharmacy User and Super Admin | 1. GET as each role.<br>2. Clear the flag for Doctor and Pharmacy User and retry. | First three blocked with 403 `password_change_required`; Super Admin exempt; retries succeed. | [A] Three blocked, Super Admin received 200 and both retries returned the selected ID. | Automated | Pass | `test_directory_access_rules`, `test_remaining_directory_roles_and_first_login_gate` |
| `TC-DISC-02-010` | DISC-02 availability | Exact cutoff and chronological order | Insert 30-minute windows at T+90 min, T, then T−60 min | 1. Freeze request time at T.<br>2. GET detail and compare ranges. | Only T and T+90, in that order, with IDs and ISO start/end values. | [A] Exact boundary included, elapsed window excluded and both ranges matched. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows` |
| `TC-DISC-02-011` | DISC-02 availability | Ongoing window | Only window runs from five minutes ago to 25 minutes ahead | 1. GET detail.<br>2. Inspect `availability`. | Already-started window excluded. | [A] Returned `[]`. | Automated | Pass | `test_empty_and_already_started_schedule` |
| `TC-DISC-02-012` | DISC-02 availability | Equal starts | Tomorrow at the same time, insert 60-minute then 30-minute rows directly | 1. GET detail.<br>2. Compare slot IDs. | Ascending ID breaks the tie regardless of end time. | [A] Longer, lower-ID window appeared first. | Automated | Pass | `test_equal_start_times_are_ordered_by_slot_id` |
| `TC-DISC-02-013` | DISC-02 availability | Isolate schedules | Other doctor at T+60 min; selected doctor at T and T+90 min | 1. GET selected ID at T.<br>2. Compare returned slot IDs. | No other doctor's slot appears. | [A] Only the two selected slots matched. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows` |
| `TC-DISC-02-014` | DISC-02 availability | No stored windows | Visible doctor with no slots | 1. GET detail.<br>2. Read `doctor.availability`. | Profile contains an empty array. | [A] Initial request returned `[]` inside the profile. | Automated | Pass | `test_empty_and_already_started_schedule` |
| `TC-DISC-02-015` | DISC-01 compatibility | Compare search with detail | Case 010 data, specialty Retina | 1. GET detail.<br>2. Search `/api/doctors/?specialty=Retina` and compare. | Same doctor; search retains the past slot alongside both later slots. | [A] One matching result carried all three IDs; detail carried two. | Automated | Pass | `test_patient_sees_only_selected_public_profile_and_upcoming_windows` |
| `TC-DISC-02-016` | DISC-02 client | Fresh authenticated request | Mock `{doctor}` with ID 42, abort signal | 1. Call `getDoctorDetail("42", signal)`.<br>2. Inspect fetch and return value. | One GET `/api/doctors/42/`, credentials `include`, cache `no-store`, same signal; unwrap doctor. | [A] Call count, options and returned object matched. | Automated | Pass | `detail uses the selected ID and a fresh authenticated GET` |
| `TC-DISC-02-017` | DISC-02 client | Invalid route IDs | Empty string, `0`, `-1`, `42/other`, `9007199254740992` | 1. Call detail helper for each input.<br>2. Count fetches. | Null for each, no API call. | [A] Five nulls and zero fetches. | Automated | Pass | `invalid profile IDs never reach the API` |
| `TC-DISC-02-018` | DISC-02 client | Mismatched or malformed profile | Request 42; respond with ID 43 or ID 42 and null availability | 1. Supply each response.<br>2. Inspect rejection. | Reject both as `Invalid doctor profile`. | [A] Both promises rejected with the expected error. | Automated | Pass | `a different doctor or invalid schedule cannot be shown as the selected profile` |
| `TC-DISC-02-019` | D-004 | Detail 401 | Mock `not_authenticated` | 1. Request 42.<br>2. Inspect rejection and navigation. | Reject and redirect to `/login?reason=expired`. | [A] Mock navigation recorded the expired-login destination. | Automated | Pass | `detail handles 401 not_authenticated` |
| `TC-DISC-02-020` | D-016 | Password gate 403 | Mock `password_change_required` | 1. Request 42.<br>2. Inspect rejection and navigation. | Reject and redirect to `/change-password`. | [A] Rejection and destination matched. | Automated | Pass | `detail handles 403 password_change_required` |
| `TC-DISC-02-021` | DISC-02 client | Ordinary 403 | Mock `forbidden` | 1. Request 42.<br>2. Inspect rejection and navigation. | Reject without redirect. | [A] Request rejected; no navigation calls. | Automated | Pass | `detail handles 403 forbidden` |
| `TC-DISC-02-022` | DISC-01 / DISC-02 | Different 404 meanings | Mock 404 for detail and search | 1. Request 42.<br>2. Search page 3. | Detail returns null; search sets `invalidPage`. | [A] Both values matched. | Automated | Pass | `404 means missing profile, while search reports an invalid page` |
| `TC-DISC-02-023` | DISC-02 client | Server and network recovery | Mock 503, offline exception, then valid response | 1. Request 42 three times.<br>2. Compare outcomes. | First two reject; fresh request returns doctor. | [A] Load and offline errors preceded success on call three. | Automated | Pass | `server and network failures reject; a fresh request can recover` |
| `TC-DISC-02-024` | DISC-01 compatibility | Preserve filters in requests | Frozen filters: padded “Eye & Care”, Example, Lahore, Retina, page 2 | 1. Search doctors and clinics.<br>2. Decode both URLs. | Correct endpoints; trimmed query, name, city, specialty and page 2 preserved. | [A] Both paths and parameter sets matched. | Automated | Pass | `doctor and clinic searches send the applied filters and page without changing them` |
| `TC-DISC-02-025` | DISC-02 availability | Respect mixed offsets | UTC display, Jan 12 2027 | 1. Format 14:00 +05:00 to 09:30Z.<br>2. Read both endpoints. | Jan 12, 9:00–9:30 UTC. | [A] Date, times and UTC label matched. | Automated | Pass | `shows both boundaries in local time, respecting API offsets` |
| `TC-DISC-02-026` | DISC-02 availability | Overnight range | UTC display, Jan 12–13 2027 | 1. Format 23:30Z to 00:30Z next day.<br>2. Inspect dates. | Jan 12 at 11:30 PM through Jan 13 at 12:30 AM. | [A] Both dates and clock values matched. | Automated | Pass | `shows both dates across midnight` |
| `TC-DISC-02-027` | DISC-02 availability | Invalid timestamps | Empty start, end `invalid` | 1. Call `formatWindow`.<br>2. Read fallback. | “Time unavailable”. | [A] Exact fallback matched. | Automated | Pass | `does not invent times for invalid windows` |
| `TC-DISC-02-028` | DISC-02 availability | Local date rollover with seconds | Asia/Karachi, Jan 12 2027, 20:00:15–20:30:45 UTC | 1. Format range.<br>2. Compare with mocked browser display. | Jan 13, 1:00:15–1:30:45 AM local time. | [A] Date and seconds matched. [B] Chromium showed the range with GMT+5. | Automated / Browser | Pass | `local time can move both boundaries to the next day and retain seconds`; S2-31 display checks |
| `TC-DISC-02-029` | DISC-01 / DISC-02 | Select from filtered page two | 11 matches plus a nonmatch; `q=eye clinic`, `name=example`, `specialty=ret`, `city=lah` | 1. Follow `next` after ten results.<br>2. GET the remaining ID and compare.<br>3. Request page 3. | Detail equals selected fixture; page 3 returns 404. | [A] Pages contained ten then one; detail matched and page 3 returned 404. | Automated | Pass | `DoctorDetailApiTests.test_filtered_second_page_links_to_selected_doctor` |
| `TC-DISC-02-030` | DISC-02 all criteria | Search to profile by keyboard | Patient in clinic search with an eligible doctor | 1. Choose View clinic doctors.<br>2. Press Enter on View profile.<br>3. Compare displayed details and windows. | Selected name, specialty, clinic, city, fee and both upcoming ranges appear; past range omitted. | [R] Enter opened the selected profile with all requested fields and two upcoming ranges. [M] Selection and information confirmed. | Integration | Pass | S2-30 real browser/API and manual checks |
| `TC-DISC-02-031` | DISC-02 availability | Empty schedule display | Second doctor without upcoming windows | 1. Open the second profile.<br>2. Inspect schedule section. | Profile loads with a no-upcoming-availability message. | [R] Second profile showed the empty state. [M] Empty availability confirmed. | Integration | Pass | S2-30 real browser/API and manual checks |
| `TC-DISC-02-032` | DISC-02 fee | Zero, decimal and missing fee | Mock `consultation_fee` as `"0.00"`, `"1250.50"`, then null | 1. Load each variant.<br>2. Read Consultation fee. | `0.00`, `1250.50`, then “Not listed”; no assumed currency. | [B] Chromium displayed zero, decimal and missing values correctly. | Browser | Pass | S2-31 mocked display checks |
| `TC-DISC-02-033` | DISC-02 optional fields | Biography and years | Mock populated or whitespace-only biography; one, multiple or null years | 1. Load variants.<br>2. Inspect About the doctor and Experience. | Show nonblank biography only; display “1 year”, plural “years” or “Not listed”. | [B] Biography visibility and all three experience forms matched. | Browser | Pass | S2-31 mocked display checks |
| `TC-DISC-02-034` | DISC-02 availability | Explain scheduled hours | Mock nonempty schedule | 1. Open profile.<br>2. Read schedule notice. | Warn that hours do not guarantee an appointment and advise confirming with the clinic. | [B] Booking disclaimer displayed correctly. | Browser | Pass | S2-31 mocked display checks |
| `TC-DISC-02-035` | DISC-02 errors | Missing profile in browser | Absent positive ID | 1. Open its profile route.<br>2. Inspect response and page. | Real 404 leads to the “Doctor not found” state. | [R] S2-30 recorded a successful missing-ID 404 check. | Integration | Pass | S2-30 real browser/API; `ProfileRequest` for state wording |
| `TC-DISC-02-036` | D-004 | Invalid browser session | Invalid session on protected route | 1. Open the profile.<br>2. Inspect destination. | Redirect to `/login?reason=expired`. | [R] Browser reached the expired-login URL. | Integration | Pass | S2-30 real browser/API |
| `TC-DISC-02-037` | DISC-02 recovery | Loading, 503 and retry | Temporary wrapper delays detail 1.5 seconds and returns 503 once | 1. Open profile and observe loading.<br>2. Inspect error.<br>3. Choose Try again with API restored. | Loading, then error with retry, then requested profile. | [B] Delayed failure exposed loading and error. [R] Retry loaded real API data. | Integration | Pass | S2-30 simulated failure and real retry |
| `TC-DISC-02-038` | DISC-02 recovery | Sustained network failure | Mock detail endpoint disconnected for ID 42 | 1. Keep disconnected until alert appears.<br>2. Restore connection and choose Try again. | Alert offers retry; recovered request shows doctor 42. | [B] Sustained outage produced the alert; retry loaded 42. | Browser | Pass | S2-31 problems and recovery |
| `TC-DISC-02-039` | DISC-01 return | Restore filters and page two | Filtered results; separate two-page manual fixture | 1. Open a profile and choose Back to doctor search.<br>2. Repeat from page two without reloading. | Applied filters persist; returning from page two restores that page. | [R] Clinic filter retained. [M] Jawad confirmed retained filters and page two. | Integration / Manual | Pass | S2-30 browser and manual navigation checks |
| `TC-DISC-02-040` | DISC-02 accessibility | Windows Narrator | Windows Narrator enabled | 1. Navigate to a profile with Narrator active.<br>2. Listen for announcements. | Narrator announces profile navigation feedback. | [M] Jawad confirmed announcements. No transcript or state-by-state breakdown recorded. | Manual | Pass | S2-30 manual verification, Windows Narrator |
| `TC-DISC-02-041` | DISC-02 layout | Desktop and mobile emulation | Chrome at 1440 and 390 CSS pixels | 1. Open profile at each width.<br>2. Check for horizontal overflow. | Content fits both widths. | [R] No horizontal overflow at either width. [M] Layouts confirmed. | Browser / Manual | Pass | S2-30 viewport and manual checks |
| `TC-DISC-02-042` | DISC-02 layout | Physical mobile device | Physical phone with an authenticated test session | 1. Open a result by touch.<br>2. Inspect fields and schedule.<br>3. Return to results. | Content fits and navigation remains usable. | [X] No physical-device result recorded. | Manual | Pending | S2-30 and S2-31 mobile coverage limitations |

*Table 2: TC-DISC-02 Doctor Profile Test Case Matrix (DISC-02 / RET-101).*

## 4. Acceptance Criteria Cross-Check

| Acceptance area | Covered by | Result |
|---|---|---|
| Doctor specialty | `001`, `029`, `030` | Selected `specialty` matched the fixture and appeared on the real profile. |
| Location and clinic | `001`, `006`, `030` | `clinic_id` and `clinic_name` identify the clinic; Location displays the doctor's `city`. |
| Consultation fee | `001`, `003`, `030`, `032` | Both API aliases match; the UI preserves two decimals and distinguishes zero from missing. |
| Scheduled availability | `010`–`015`, `025`–`028`, `030`, `031`, `034` | Upcoming doctor-specific ranges, local times, empty schedule and booking warning covered. |

*Table 3: DISC-02 acceptance criteria cross-check against SD-DISC-02 Figure 2.*

## 5. Result Summary and Limitations

| Classification | Count | Notes |
|---|---:|---|
| Pass | 41 | 001–029 primarily automated; 030–041 browser or manual. Each row counts once. |
| Fail | 0 | Expected error responses and simulated outages met their test expectations. |
| Pending | 1 | 042: physical-device verification remains unconfirmed. |
| **Total** | **42** | Historical scenario outcomes; suite execution counts are reported separately. |

- **Dependencies:** The Sprint 2 planning table uses older numbering and lists detail API work as dependent on slot API work. S2-29 through S2-31 and SD-DISC-02 report contradictory Jira descriptions and dependency relationships for RET-134 (S2-29 detail) and RET-137 (S2-32 / DOC-07 slot management). The checkout does not establish exact Jira link directions. Jawad approved using Sprint 1's DOC-01 [AvailabilitySlot model](../../../../../backend/accounts/models.py) independently of S2-32.
- **Availability:** The [ERD](../../../../Sprints/diagrams/RetaraERD.pdf) stores reservation status on `APPOINTMENT`. Detail checks no appointment reservations and holds no slots. Booking and adding, editing or removing slots are outside DISC-02. Confirm timing with the clinic.
- **Search:** DISC-01 behavior remains unchanged. Search includes stored past windows. Detail filters at request time. The shared layout retains search state during in-app navigation; a full reload or new tab starts a fresh context.
- **Access:** The [Patient shell](../../../../../frontend/components/patient/PatientShell.tsx) checks workspace role. The API allows all authenticated roles subject to [D-016](../../../../ai/DECISIONS.md), which exempts Patient and Super Admin. The [dashboard guard](../../../../../frontend/proxy.ts) sends a missing cookie to `/login`. Cases 007 and 019 cover API failures; 036 covers an invalid browser session. No separate missing-cookie browser run is claimed.
- **Evidence limits:** The [client](../../../../../frontend/lib/api/search.ts) and [session helper](../../../../../frontend/lib/api/auth.ts) tests verify request handling. They do not establish rendered UI behavior. Keyboard evidence covers Enter on the profile link; no complete keyboard-only audit was recorded. Consult a qualified eye-care professional for medical advice.
