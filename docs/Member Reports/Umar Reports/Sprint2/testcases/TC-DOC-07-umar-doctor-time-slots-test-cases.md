# TC-DOC-07: Test Cases for DOC-07 (Doctor Time Slots)

- **Ticket**: `RET-159 / TC-DOC-07`
- **Sprint**: Sprint 2 (`DOC-07`: Doctor time slots — list, add, edit, remove)
- **Related Tickets**: `RET-158` (`SD-DOC-07`), `RET-137` (`S2-32`), `RET-138` (`S2-33`), `RET-139` (`S2-34`)
- **Author**: Muhammad Umar Zarar
- **Branch**: `docs/RET-159-tc-doc-07-test-case-table`

---

## 1. Test Environment & Execution Summary

| Layer | Tooling / Configuration | Verification Command | Observed Result |
|---|---|---|---|
| **Database** | PostgreSQL 16 (`docker-compose.yml`, `retara-db`) | `docker compose up -d db` | Healthy on `localhost:5432` |
| **Backend Automated Suite** | Django 5.2.20 + DRF (`config.settings`, `test_retara`) | `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.DoctorAvailabilitySlotApiTests accounts.tests.DoctorProfileApiTests accounts.tests.DoctorDetailApiTests accounts.tests.OrganizationAndDoctorModelTests --verbosity=2` | **`Ran 31 tests in 71.279s — OK`** (`5/5` Slot CRUD, `7/7` Profile, `9/9` Detail, `10/10` Models) |
| **Frontend Automated Suite** | Node.js `node:test` + `typescript.transpileModule` (`frontend/tests/doctor-slots.test.mjs`) | `node --test tests/doctor-slots.test.mjs` | **`4/4` passed in `477.27ms`** (`0` failed, `0` skipped) |
| **ESLint & TypeScript** | ESLint 9 + Next.js `typegen` + `tsc` (`frontend/`) | `npm run lint`, `npx next typegen`, `npx tsc --noEmit` | `0` lint errors/warnings, `0` TypeScript errors |
| **Production Build** | Next.js 16.4.6 (`Turbopack`, `frontend/`) | `NEXT_PUBLIC_LANDING_URL=http://localhost:3001 npm run build` | **`29/29` routes emitted**, including `/doctor/availability` |
| **Manual Browser E2E** | Chrome against `http://localhost:3000/doctor/availability` (`dev_doctor`) | Interactive add, validation, edit, remove, and reload checklist (`TC-DOC-07-10`) | **Pending Manual Check** (UI implemented & build-verified in `RET-138`; live browser E2E run pending) |

---

## 2. DOC-07 Test Coverage Summary

| Coverage Group | Scope Covered | Test Case IDs | Verification Basis | Count & Status |
|---|---|---|---|---|
| **Backend Slot API (`DoctorAvailabilitySlotApiTests`)** | Auth/RBAC (`401`/`403`), chronological own-slot list, create + validation + overlap, edit + self-non-collision + ownership (`404`), delete + ownership (`204`/`404`) | `TC-DOC-07-01` – `TC-DOC-07-05` | Executed in `RET-139` (`test/RET-139-test-doctor-time-slots`) on PostgreSQL 16 | **5 / 5 Pass** |
| **Backend Doctor Regression Suites** | Doctor self-profile (`7/7`), public detail (`9/9`), `Clinic`/`Pharmacy`/`Doctor` models (`10/10`) | `DOC-01`, `DISC-02`, `RET-29` regression | Executed in same PostgreSQL 16 test run (`31/31` total) | **26 / 26 Pass** |
| **Frontend Slot Client & UI (`doctor-slots.test.mjs`)** | `listMyDoctorSlots`, `createMyDoctorSlot`, `updateMyDoctorSlot`, `deleteMyDoctorSlot`, `DoctorAvailabilityManager` & `DoctorShell` wiring | `TC-DOC-07-06` – `TC-DOC-07-09` | Executed in `RET-139` (`node --test`) + `lint`/`typegen`/`tsc`/`build` | **4 / 4 Pass** |
| **Manual Browser E2E (`/doctor/availability`)** | Interactive add, `end <= start` & overlap error display, inline edit, inline remove confirmation, reload persistence | `TC-DOC-07-10` | UI implemented & built (`29/29` routes) in `RET-138`; live browser run pending | **1 Pending Manual Check** |

*Table 1: DOC-07 Doctor Time Slots Test Coverage Summary (RET-159 / TC-DOC-07).*

---

## 3. DOC-07 Test Case Matrix

| Test Case ID | Story / Backlog ID | Test Scenario / Title | Category | Preconditions & Test Input | Execution Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|---|
| `TC-DOC-07-01` | `DOC-07` / `RET-137` | Authorization & role enforcement on `/api/doctors/me/slots/` | Security / RBAC | Anonymous client, `patient` user, and `doctor` with `must_change_password=True` | 1. `GET`/`POST /api/doctors/me/slots/` anonymously. 2. `GET`/`POST` as `patient`. 3. `GET` as pending-password-change `doctor`. | Anonymous returns `401 not_authenticated`; `patient` returns `403 forbidden`; pending doctor returns `403 password_change_required`. | `DoctorAvailabilitySlotApiTests.test_authorization_enforcement` passed on PostgreSQL 16. | Pass |
| `TC-DOC-07-02` | `DOC-07` / `RET-137` | List returns only authenticated doctor's own slots ordered by `slot_start, id` | Positive | `doctor_1` has slots at `14:00` and `09:00`; `doctor_2` has slot at `08:00` | 1. Authenticate as `doctor_1`. 2. `GET /api/doctors/me/slots/`. | `200 OK` with `[early_slot.id, late_slot.id]`; `other_slot.id` excluded. | `DoctorAvailabilitySlotApiTests.test_list_returns_only_own_slots_ordered_by_start_and_id` passed on PostgreSQL 16. | Pass |
| `TC-DOC-07-03` | `DOC-07` / `RET-137` | Create slot (`201`), reject `slot_end <= slot_start`, reject overlaps, allow adjacent | Positive / Validation | Authenticated `doctor_1`; valid `09:00–10:00`, invalid `12:00–11:00`, overlapping `09:30–10:30`, adjacent `10:00–11:00` | 1. `POST` valid slot. 2. `POST` invalid range. 3. `POST` overlapping range. 4. `POST` adjacent range. | Valid returns `201 Created`; invalid returns `400 invalid_availability`; overlap returns `400 overlapping_availability`; adjacent returns `201 Created`. | `DoctorAvailabilitySlotApiTests.test_create_slot_validation_and_overlap_rejection` passed on PostgreSQL 16. | Pass |
| `TC-DOC-07-04` | `DOC-07` / `RET-137` | Edit slot (`PATCH`/`PUT`), self-non-collision, overlap rejection, and `404` ownership check | Positive / Security | `doctor_1` owns `slot_a` (`09:00–10:00`) & `slot_b` (`11:00–12:00`); `doctor_2` owns `foreign_slot` | 1. `PATCH` `slot_a` end to `10:30`. 2. `PUT` `slot_a` `08:30–10:00`. 3. `PATCH` invalid end `08:00`. 4. `PATCH` overlapping `11:30`. 5. `PATCH` `foreign_slot` and `999999`. | Self-edit `PATCH` & `PUT` return `200 OK`; invalid returns `400 invalid_availability`; overlap returns `400 overlapping_availability`; foreign & missing return `404 slot_not_found`. | `DoctorAvailabilitySlotApiTests.test_edit_slot_self_non_collision_overlap_and_ownership` passed on PostgreSQL 16 (`datetime.fromisoformat` verified). | Pass |
| `TC-DOC-07-05` | `DOC-07` / `RET-137` | Delete owned slot (`204`) and reject missing or foreign slot (`404`) | Positive / Security | `doctor_1` owns `own_slot`; `doctor_2` owns `foreign_slot` | 1. `DELETE` `foreign_slot`. 2. `DELETE` `999999`. 3. `DELETE` `own_slot`. | Foreign & missing return `404 slot_not_found` (`foreign_slot` preserved); owned deletion returns `204 No Content` and removes row. | `DoctorAvailabilitySlotApiTests.test_delete_slot_and_ownership_checks` passed on PostgreSQL 16. | Pass |
| `TC-DOC-07-06` | `DOC-07` / `RET-138` | `listMyDoctorSlots` parses `200` slots and flags `401`/`403` cleanly | Positive / Security | Mocked `apiFetch` returning `200`, `401`, and `403` | 1. Call `listMyDoctorSlots()` for each mocked status. | Calls `GET /api/doctors/me/slots/`; returns `{ ok: true, slots }` on `200`, `unauthenticated: true` on `401`, and `forbidden: true` on `403`. | `doctor-slots.test.mjs`: `listMyDoctorSlots returns slots on 200 and flags 401/403 cleanly` passed (`74.34ms`). | Pass |
| `TC-DOC-07-07` | `DOC-07` / `RET-138` | `createMyDoctorSlot` posts payload and surfaces `overlapping_availability` | Positive / Validation | Mocked `apiFetch` returning `201` and `400 overlapping_availability` | 1. Call `createMyDoctorSlot(...)` for valid and overlapping payloads. | Calls `POST /api/doctors/me/slots/`; returns `{ ok: true, slot }` on `201` and `error.code === "overlapping_availability"` on `400`. | `doctor-slots.test.mjs`: `createMyDoctorSlot posts payload and surfaces overlapping_availability` passed (`20.55ms`). | Pass |
| `TC-DOC-07-08` | `DOC-07` / `RET-138` | `updateMyDoctorSlot` and `deleteMyDoctorSlot` handle `200`/`204` and `404 slot_not_found` | Positive / Negative | Mocked `apiFetch` returning `200` (`PATCH`), `204` (`DELETE`), and `404 slot_not_found` | 1. Call `updateMyDoctorSlot(5, ...)`. 2. Call `deleteMyDoctorSlot(5)`. 3. Call `deleteMyDoctorSlot(999)`. | Calls `PATCH`/`DELETE /api/doctors/me/slots/<id>/`; returns `ok: true` on `200`/`204` and `error.code === "slot_not_found"` on `404`. | `doctor-slots.test.mjs`: `updateMyDoctorSlot and deleteMyDoctorSlot handle 200/204 and 404 slot_not_found` passed (`11.52ms`). | Pass |
| `TC-DOC-07-09` | `DOC-07` / `RET-138` | `DoctorAvailabilityManager` and `DoctorShell` expose `/doctor/availability` without `window.confirm` | Integration / UI | `DoctorAvailabilityManager.tsx`, `DoctorShell.tsx`, `app/doctor/availability/page.tsx` | 1. Inspect source files for route link, CRUD helper calls, inline confirmation, and absence of `window.confirm`. | `DoctorShell` links `/doctor/availability`; page mounts `DoctorAvailabilityManager`; uses inline `"Confirm remove"` without `window.confirm`. | `doctor-slots.test.mjs` passed (`2.23ms`); `lint`, `typegen`, `tsc --noEmit`, and `29/29` `next build` passed. | Pass |
| `TC-DOC-07-10` | `DOC-07` / `RET-138` | Interactive `/doctor/availability` E2E: add, invalid/overlap errors, inline edit, inline remove, reload persistence | E2E / UI | Authenticated `dev_doctor` (`dev-only-pass-123`) on `http://localhost:3000/doctor/availability` with `RET-137` backend running | 1. Add slot (`end <= start`, overlap, valid). 2. Edit slot inline and save. 3. Reload page. 4. Remove slot via `"Confirm remove"` and reload. | Client/server validation banners appear cleanly; valid add/edit/remove persist in PostgreSQL across reloads. | UI & API built cleanly (`RET-138` / `RET-139`); live browser E2E run pending. | Pending Manual Check |

*Table 2: DOC-07 Doctor Time Slots Test Case Matrix (RET-159 / TC-DOC-07).*
