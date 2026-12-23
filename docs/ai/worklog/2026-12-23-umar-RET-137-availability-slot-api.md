# RET-137 / S2-32 - Implement availability slot API (add, edit, remove)
- Date: 2026-12-23
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feat/RET-137-availability-slot-api` / PR not opened yet

## What I changed
- Updated `backend/accounts/serializers.py`:
  - Extended `AvailabilitySlotInputSerializer` to support partial updates (`context={"existing_slot": slot}`) while enforcing `slot_end > slot_start` (`400 invalid_availability`).
  - Added `serialize_availability_slot(slot)` and reused it inside `_serialize_availability(doctor)` to avoid duplicate slot serialization logic.
- Updated `backend/accounts/views.py` and `backend/accounts/urls.py` with dedicated doctor availability slot endpoints (while preserving `DoctorMeProfileView` and `GET /api/doctors/<doctor_id>/`):
  - `GET /api/doctors/me/slots/` (`DoctorMeSlotListCreateView.get`): lists the authenticated doctor's `AvailabilitySlot` rows ordered by `slot_start, id` (`200 {"slots": [...]}`).
  - `POST /api/doctors/me/slots/` (`DoctorMeSlotListCreateView.post`): validates `slot_end > slot_start`, locks the `Doctor` row inside `transaction.atomic()`, rejects overlapping slots (`400 overlapping_availability`), and creates a new `AvailabilitySlot` (`201 {"slot": {...}}`).
  - `PATCH` / `PUT /api/doctors/me/slots/<slot_id>/` (`DoctorMeSlotDetailView.patch` / `.put`): verifies `IsAuthenticated`, `PasswordChangeCompleted`, `IsDoctor`, and slot ownership (`404 slot_not_found` if missing or owned by another doctor), validates `slot_end > slot_start` and non-overlap excluding `<slot_id>`, and commits the update (`200 {"slot": {...}}`).
  - `DELETE /api/doctors/me/slots/<slot_id>/` (`DoctorMeSlotDetailView.delete`): verifies ownership (`404 slot_not_found` if missing or owned by another doctor) and deletes the slot (`204 No Content`).
- Updated `docs/api/doctors.md` (Section 4) documenting all new endpoints, request/response JSON contracts, and error codes (`401`, `403`, `404`, `400`).
- Left `frontend/` and all existing migrations untouched.

## Files touched
- `backend/accounts/serializers.py`
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `docs/api/doctors.md`
- `docs/ai/worklog/2026-12-23-umar-RET-137-availability-slot-api.md` (new)

## How to run and verify
Against PostgreSQL 16 (`retara-db`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: `System check identified no issues (0 silenced).`
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: `No changes detected`
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.DoctorProfileApiTests accounts.tests.DoctorDetailApiTests accounts.tests.OrganizationAndDoctorModelTests --verbosity=2`: **`Ran 26 tests in 42.001s — OK`**

## Decisions and assumptions
- Returned `404 slot_not_found` for both non-existent slot IDs and slot IDs belonging to another doctor (preventing slot ID enumeration), while non-`doctor` roles receive `403 forbidden` and unauthenticated requests receive `401 not_authenticated`.
- Used `Doctor.objects.select_for_update()` inside `transaction.atomic()` when adding/editing slots so concurrent slot mutations by the same doctor cannot race past the overlap check.

## Problems met and how they were fixed
- None; Django checks and all 26 doctor regression tests passed cleanly on PostgreSQL 16.

## Open issues / next steps
- Wire the Doctor Workspace time-slots UI (`RET-138`) to `/api/doctors/me/slots/` and `/api/doctors/me/slots/<slot_id>/`.
- Add dedicated unit/API tests for `DoctorMeSlotListCreateView` and `DoctorMeSlotDetailView` in `RET-139`.
