# TC-PAT-01: Patient Profile Test Case Table (PAT-01 / RET-100)

- **Ticket**: `TC-PAT-01`
- **Parent story**: `PAT-01` (`RET-100`)
- **Sprint**: Sprint 2
- **Author**: Jawad Ahmad
- **Branch**: `feature/jawad-TC-PAT-01-patient-profile-test-cases`
- **Base commit reviewed**: `e63a724`
- **Scope**: Documentation only. All examples use fictional data.

## 1. Evidence Basis and Status Legend

The [Sprint 2 report](../../../../Sprints/report/Retara-Sprint2.docx) defines **AC1**: Profile can be added and edited, and **AC2**: Input is validated and saved correctly. The matrix uses the current assignments and follows [SD-PAT-01](../diagrams/SD-PAT-01-patient-profile-sequence.md): Figure 1 covers retrieval, Figure 2 covers the editor and Figure 3 covers validation and storage.

| Marker | Recorded evidence |
|---|---|
| `[A]` | Django tests on isolated PostgreSQL. [S2-26](../../../../ai/worklog/2026-12-21-jawad-S2-26-patient-profile-api.md) introduced the API tests. [S2-28](../../../../ai/worklog/2026-12-22-jawad-S2-28-patient-profile-tests.md) recorded 18/18 focused and 125/125 full suite passes after the date fix, zero expected failures. |
| `[F]` | S2-28 Node tests: 11/11 passed. Seven form tests exercise `prepareProfile`; four client tests use `apiFetch` with mocked fetch. |
| `[M]` | Jawad's manual UI checks in [S2-27](../../../../ai/worklog/2026-12-22-jawad-S2-27-patient-profile-ui.md). |
| `[L]` | S2-27 headless Chrome with a prepared Django session, live Next.js and PostgreSQL. Mobile widths were emulated. |
| `[B]` | S2-28 headless Chrome with mocked API responses. Covers browser behavior only. |
| `[T]` | [TC-PAT-01 targeted verification](../../../../ai/worklog/2026-12-22-jawad-TC-PAT-01-patient-profile-test-cases.md): one temporary Django transaction test on isolated PostgreSQL, separate from S2-28. |

**Pass** means the cited execution supports the scenario at the stated layer. **Pending** means the specific execution is missing. Test references resolve in section 5. Multiple rows may cite different assertions in one test.

## 2. Coverage Summary

| Area | TC-PAT-01 suffixes | Cases | Pass | Pending |
|---|---|---:|---:|---:|
| Functional | 001–008 | 8 | 8 | 0 |
| Validation | 009–016 | 8 | 8 | 0 |
| Security and data integrity | 017–024 | 8 | 8 | 0 |
| Frontend | 025–034 | 10 | 10 | 0 |
| **Total** | **001–034** | **34** | **34** | **0** |

*Table 1: TC-PAT-01 coverage summary.*

## 3. Patient Profile Test Case Matrix

Unless stated otherwise, use a signed-in Patient and the [profile endpoint](../../../../api/patients.md) `/api/patients/me/profile/`. Writes use JSON and the current [session and CSRF header](../../../../api/auth.md). Successful GET, PATCH and PUT return `200` with a `patient` object. The page uses PATCH. Inputs appear in **Test Steps**. Dates use the server's local day (`Asia/Karachi`).

### 3.1 Functional

| Test Case ID | Requirement | Test Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Test Type | Status | Evidence or Test Reference |
|---|---|---|---|---|---|---|---|---|---|
| `TC-PAT-01-001` | AC1 | First read | Sam Example; no profile | GET; inspect body and row count. | `200`; account name, null birth date and age, empty gender, phone and city. No insert. | [A] Exact body matched; no row existed afterward. | Django | Pass | D01 |
| `TC-PAT-01-002` | AC1, AC2 | Create and retrieve | No profile | PATCH Pat Example, `2000-01-01`, `undisclosed`, `+1 202-555-0147`, Lahore with surrounding text spaces. GET again. | `200`; trimmed values, age equal to local year minus 2000, one linked row. | [A] GET matched the creation response; account name and single row verified. | Django | Pass | D02 |
| `TC-PAT-01-003` | AC1, AC2 | Partial edit persists | London profile with phone, gender and birth date | GET; PATCH only `{"city":" York "}`; GET again. | City becomes York; omitted fields retain their values. | [A] Both responses matched the prior profile with only city changed. | Django | Pass | D11 |
| `TC-PAT-01-004` | AC1, AC2 | Partial PUT and clears | Saved profile as in 002 | PUT `{"phone":"","date_of_birth":null,"gender":"other"}`; compare row and GET. | `200`; phone empty, birth date and age null, gender changed; name, city and row retained. | [A] Full body, unchanged primary key and later GET matched. Separate PUT status check passed. | Django | Pass | D02, D07 |
| `TC-PAT-01-005` | AC1, AC2 | Clear optional text | Populated profile | PATCH `{"city":"","gender":""}`; reload row. | Both values clear; phone and birth date remain. | [A] Response and refreshed row confirmed the clears and preserved fields. | Django | Pass | D11 |
| `TC-PAT-01-006` | AC1, AC2 | Legacy account and canonical name | Blank `User.full_name`; no profile | PATCH only London as city, then only `" Pat Example "` as name. GET profile and `/api/auth/me/`. | First save allowed; both reads show Pat Example. Username, city and profile identity remain. | [A] City saved; trimmed name agreed across reads, username and row key unchanged. | Django | Pass | D10 |
| `TC-PAT-01-007` | AC2 | Birthday boundary | Born `2002-07-05` | Evaluate `Patient.age` on July 4 and 5, 2026. | Completed years change from 23 to 24 on the birthday. | [A] Model returned 23 then 24. | Django | Pass | D03 |
| `TC-PAT-01-008` | AC2 | Today and leap day | Local date controlled for reads | PATCH today's date, then `2000-02-29`. GET as of Feb 28, Feb 29 and Mar 1, 2024. | Age zero today; leap-day ages 23, 24, 24. | [A] All four ages matched; leap-day write returned `200`. | Django | Pass | D12 |

### 3.2 Validation

| Test Case ID | Requirement | Test Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Test Type | Status | Evidence or Test Reference |
|---|---|---|---|---|---|---|---|---|---|
| `TC-PAT-01-009` | AC2 | Name and city limits | Fresh fixtures for valid and invalid writes | PATCH 150-character name and 80-character city; repeat separately at 151 and 81. Try whitespace or number for name, list for city. | Limits persist; each invalid write returns `400 validation_error` on its field. | [A] GET matched both maxima; invalid cases left name unchanged and no profile. [F] Unicode limits also passed. | Django + form | Pass | D04, D14, F06 |
| `TC-PAT-01-010` | AC2 | Invalid calendar or future date | No profile | PATCH `2001-02-29` and tomorrow separately with a name change. | `400 validation_error` for `date_of_birth`; no partial save. | [A] Both rejected; original name retained, no row created. | Django | Pass | D04 |
| `TC-PAT-01-011` | AC2 | Strict `YYYY-MM-DD` regression | No profile | PATCH each of `2000-1-1`, `2000-1-01`, `2000-01-1`, `20000101`, `2000-W02-1`. | `400` with `fields.date_of_birth` for each; no insert. | [A] **Resolved:** `2000-1-1` previously returned `200`. All five now returned `400`; no row. | Django | Pass | D13, S2-28 |
| `TC-PAT-01-012` | AC2 | Gender choices and invalid values | Separate create/edit fixtures | Save `undisclosed`, `other` and `male` as in 002, 004 and D14. PATCH `invalid`, `Female` and `null` separately. | Valid choices round-trip; invalid values return `400` on gender. | [A] Three choices read back; invalid submissions rejected. Empty string covered by 005. | Django | Pass | D02, D04, D14, D15 |
| `TC-PAT-01-013` | AC2 | Write `female` through API | Fictional Patient without a profile | PATCH `{"gender":"female"}`; GET again. Reconnect to PostgreSQL and query by owner. | Both requests return `200` with `patient.gender` set to `female`; one linked row stores `female`. | [T] PATCH and GET both returned `200` and `female`. A fresh connection found exactly one linked row with `gender = 'female'`. | Django transaction | Pass | TC-PAT-01 worklog, targeted verification |
| `TC-PAT-01-014` | AC2 | International phone limits | Valid profile inputs | PATCH `1234567`, `+44 (20) 7946-0123` and 15 digits separated by hyphens with leading `+` (30 characters). Read saved values. | `200`; preserve accepted formatting at both digit limits. | [A] GET or database checks matched each value. [F] Both limits accepted. | Django + form | Pass | D14, F07 |
| `TC-PAT-01-015` | AC2 | Invalid phone | Existing profile | PATCH 6 or 16 digits, 15 digits formatted to 31 characters, `1234567-`, `123+4567` or a number instead of text. GET after each. | `400` on phone; original details remain. | [A] Every GET matched the original. [F] Digit, length, misplaced plus and letter checks passed. | Django + form | Pass | D15, F07 |
| `TC-PAT-01-016` | AC2 | Empty, malformed or unsupported requests | No profile | PATCH `{}`, `[{"city":"York"}]` and truncated `{"city":` separately. Try POST and DELETE. | Empty object and array: `400` validation errors. Malformed JSON: `400 detail`. Unsupported methods: `405 detail`. | [A] Statuses matched; array had `non_field_errors`, parser and method errors had `detail`. No insert. | Django | Pass | D04, D16 |

### 3.3 Security and data integrity

| Test Case ID | Requirement | Test Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Test Type | Status | Evidence or Test Reference |
|---|---|---|---|---|---|---|---|---|---|
| `TC-PAT-01-017` | AC1 | Signed-out access | No session | Try GET, PATCH and PUT with city Test. | `401 not_authenticated`; no profile created. | [A] All three denied. [L] Signed-out GET also returned `401` through Next.js. | Django + live | Pass | D06, S2-27 |
| `TC-PAT-01-018` | AC1 | Non-Patient roles | Doctor, Clinic Administrator, Pharmacy User and Super Admin without pending change | Try GET, PATCH and PUT for each role. | `403 forbidden`; no profile created. | [A] All four roles denied on all three methods; no row. | Django | Pass | D06 |
| `TC-PAT-01-019` | AC1 | First-login restriction | Doctor with pending password change | PATCH city York. | `403 password_change_required` before ordinary role denial. | [A] Specific gate code returned; no insert. Patients are exempt under D-016. | Django | Pass | D17 |
| `TC-PAT-01-020` | AC2 | Session ownership | Patient A has no row; B has Other City | As A, append B's `user_id` query to GET and PATCH city My City. Reload both rows. | Only A's details are read and updated. | [A] Initial city empty; PATCH `200`; A had My City and B retained Other City. | Django | Pass | D05 |
| `TC-PAT-01-021` | AC2 | CSRF enforcement | CSRF checks enabled; cookie obtained | PATCH and PUT city Test without the header, then with matching `X-CSRFToken`. | `403` without header; `200` with it. | [A] Both methods returned the expected status pair. | Django | Pass | D07 |
| `TC-PAT-01-022` | AC2 | Protected, read-only and unknown keys | Saved city My City | PATCH Changed as city with one extra key per attempt: IDs, account or privilege fields, `age` or `unknown`. | `400` identifying the key; city unchanged. | [A] All 17 keys rejected individually, including `email`, `role`, `age` and `unknown`; My City retained. | Django | Pass | D05 |
| `TC-PAT-01-023` | AC2 | One-to-one link and role | Patient already linked; separate Doctor | Insert a duplicate profile, then attempt one for the Doctor. | Duplicate raises `IntegrityError`; invalid owner raises `ValidationError`. | [A] Both exceptions matched. | Django model | Pass | D08 |
| `TC-PAT-01-024` | AC2 | Atomic rollback and rejected edits | Fresh account and existing York profile in separate runs | Fail first profile save after name edit. Fail after writing New Name and London. Separately mix invalid fields with edits and GET. | Exceptions roll back name and city; invalid edits return `400` without changing saved data. | [A] First name change rolled back. Both updates were visible before the injected error; original name and York restored afterward. Invalid edits preserved the GET body. | Django | Pass | D09, D18, D15 |

### 3.4 Frontend

| Test Case ID | Requirement | Test Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Test Type | Status | Evidence or Test Reference |
|---|---|---|---|---|---|---|---|---|---|
| `TC-PAT-01-025` | AC1 | Navigation and initial display | Patient workspace; no profile row for first visit | Open Profile on desktop and follow the account link at mobile width. Inspect My profile. | `/dashboard/patient/profile` opens with account name and available details. | [M] Navigation and initial details confirmed. [L] Both layouts and first account name verified. [B] Both link targets checked. | Browser | Pass | S2-27, S2-28 |
| `TC-PAT-01-026` | AC1, AC2 | First save and name synchronization | Initial profile open | Edit name and birth date, save, inspect header and revisit dashboard. | Success notice, calculated age and updated name in header and greeting. | [M] Creation, age and header confirmed. [L] Success notice and dashboard greeting also verified. | Manual + live | Pass | S2-27 |
| `TC-PAT-01-027` | AC1, AC2 | Partial edit survives refresh | Saved details | Change only city, save, refresh and compare other fields. Check stored city. | New city persists; remaining details unchanged. | [M] Partial edit and refresh confirmed. [L] City survived refresh and matched PostgreSQL. | Manual + live | Pass | S2-27 |
| `TC-PAT-01-028` | AC1 | Cancel | Saved details in editor | Change a value; select Cancel. Check displayed values and mocked requests. | Discard draft without saving. | [M] [L] Draft discarded. [B] No write observed. | Browser | Pass | S2-27, S2-28 |
| `TC-PAT-01-029` | AC2 | Client validation feedback | Existing nonblank name | Submit blank name, future date and bad phone. Include 81-character city in form test. | UI flags invalid edits; form helper returns errors for all four fields. | [M] Phone error confirmed. [L] Name, phone and date errors seen. [F] Four error keys returned together. | Browser + form | Pass | S2-27, F02 |
| `TC-PAT-01-030` | AC1, AC2 | Read-only age and optional clears | Populated draft | Inspect age; clear birth date, gender, phone and city. Save against mock. Check form payload. | Age is output only; date becomes `null`, text becomes `""`, name omitted, displayed age clears. | [F] Exact clears matched; age edits ignored. [B] Read-only output and cleared display verified. | Form + mock browser | Pass | F01, F05, S2-28 |
| `TC-PAT-01-031` | AC2 | Prepare and send edits | Form fixtures and mocked fetch | Load; prepare first save with today's date, extra email and age. Try legacy blank name with phone only. Inspect client PATCH. | Uncached credentialed GET; trimmed changes only, no email or age. Credentialed JSON PATCH with CSRF returns server name and age. | [F] Request options and bodies matched; legacy draft sent only phone. Client returned supplied server values. | Node | Pass | F01, F03, F04, C01, C02 |
| `TC-PAT-01-032` | AC1, AC2 | Server field error and retry | Mock API; editor remains open | Return `400` with field errors on save, then `200` on retry. Inspect draft and header. | Client preserves messages; draft remains and header keeps saved name until success. Retry shows returned age and name. | [F] City error retained and same edits retried successfully. [B] Draft and header checked after `400`; retry updated header and age. | Client + mock browser | Pass | C03, S2-28 |
| `TC-PAT-01-033` | AC1, AC2 | Offline save and recovery | Editor open; connection interrupted | Save an edit offline, restore connection and resubmit without leaving the page. | Connection error; draft available for successful retry. | [F] Client returned save connection message. [L] Draft retained and retry succeeded. | Client + live | Pass | C04, S2-27 |
| `TC-PAT-01-034` | AC1 | Responsive layout | Headless Chrome | Inspect fit and header controls at 320, 360, 390, 391, 430, 820, 900 and 1360 CSS pixels. | Page fits horizontally and header controls stay separated. | [L] Fit and separation checked at all eight widths. | Live browser | Pass | S2-27 |

*Table 2: TC-PAT-01 Patient Profile Test Case Matrix (PAT-01 / RET-100), grouped by area.*

## 4. Acceptance Criteria Cross-Check

| Acceptance criterion | TC-PAT-01 suffixes | Evidence and outcome |
|---|---|---|
| AC1: Profile can be added and edited | 001–006, 017–019, 025–028, 030, 032–034 | First and later saves, access restrictions, cancellation, refresh and recovery covered. Live checks include a database comparison. |
| AC2: Input is validated and saved correctly | 002–016, 020–024, 026–027, 029–033 | Readback, field boundaries, date regression, ownership and rollback covered. Case 013 confirmed `female` through PATCH, GET and a separate database connection. |

*Table 3: Acceptance criteria cross-check. Shared cases count once in Table 1.*

## 5. Result Summary and Limitations

**34 Pass, 0 Pending.** The S2-28 focused Django run overlaps its full suite. Only case 013 received a new targeted test for this table. No full regression or browser rerun.

- The [original ERD](../../../../Sprints/diagrams/RetaraERD.pdf) shows `PATIENT.full_name`. [D-015](../../../../ai/DECISIONS.md) and the [current DBML](../../../../database/retara.dbml) place the canonical name on `User`. Age is derived. Phone accepts 7–15 digits within 30 trimmed characters, optional leading `+`, spaces, hyphens and parentheses, ending in a digit.
- The S2-28 fix checks date shape before parsing. The expected-failure marker was removed and the regression passed. Rollback assertions concern exceptions and stored values; they establish no custom HTTP response.
- Mocked clears and `400` recovery establish UI behavior only. A live browser run for those paths and physical-device keyboard/date-picker checks remain unconfirmed. Draft retention applies while the editor stays mounted.

### Automated evidence index

**Django:** [`PatientProfileTests`](../../../../../backend/accounts/test_patient_profile.py)

| Ref | Test method | Ref | Test method |
|---|---|---|---|
| D01 | `test_initial_read_does_not_create_row` | D10 | `test_legacy_first_save_and_name_only_edit_use_account_name` |
| D02 | `test_create_edit_and_clear` | D11 | `test_patch_preserves_omitted_fields_and_clears_optional_text` |
| D03 | `test_age_changes_on_birthday` | D12 | `test_birth_today_and_leap_day_age_on_later_reads` |
| D04 | `test_invalid_input_never_writes` | D13 | `test_birth_date_requires_yyyy_mm_dd` |
| D05 | `test_owner_is_session_user_and_account_fields_are_protected` | D14 | `test_maximum_lengths_and_international_phone_boundaries` |
| D06 | `test_anonymous_and_other_roles_denied` | D15 | `test_invalid_edits_preserve_existing_profile_and_account` |
| D07 | `test_csrf_required_for_writes` | D16 | `test_malformed_json_non_object_and_unsupported_methods` |
| D08 | `test_unique_link_and_role` | D17 | `test_pending_password_change_precedes_role_denial` |
| D09 | `test_profile_failure_rolls_back_name` | D18 | `test_failure_after_both_updates_rolls_back_existing_records` |

**Node:** F = [profileForm.test.mjs](../../../../../frontend/components/patient/profileForm.test.mjs), C = [patients.test.mjs](../../../../../frontend/lib/api/patients.test.mjs)

| Ref | Test name |
|---|---|
| F01 | `only changed profile fields are sent, including explicit clears` |
| F02 | `reject blank name, future birth date, invalid phone and long city together` |
| F03 | `legacy blank name allows a partial first save` |
| F04 | `first save trims text, accepts today's date and excludes account and derived fields` |
| F05 | `clear all optional fields without overwriting the saved name` |
| F06 | `name and city count Unicode characters at the limits` |
| F07 | `phone limits apply separately to digits and formatted length` |
| C01 | `load uses the current session and bypasses cached profile data` |
| C02 | `PATCH sends only edits and returns the server's name and calculated age` |
| C03 | `validation errors retain field messages and allow retrying the same edits` |
| C04 | `distinguish expired sessions, denied access, invalid responses and offline saves` |
