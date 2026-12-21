# ImageValidation - Patient Module Enhancement & FastAPI Image Validation Integration
- Date: 2026-12-21
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `ImageValidation` (uncommitted)

## What I changed
- **Django-mediated FastAPI integration (`backend/accounts/`, `backend/config/settings.py`)**:
  - Added `AI_SERVICE_URL` and `AI_SERVICE_TIMEOUT_SECONDS` to `backend/config/settings.py`.
  - Created `backend/accounts/ai_client.py` (`forward_image_validation`, `AIServiceUnavailableError`) to securely forward multipart image uploads from Django to FastAPI `POST /api/v1/images/validate` without exposing internal AI service URLs to the browser.
  - Added `PatientScreeningValidateView` (`POST /api/patient/screening/validate/`) and `PatientScreeningSummaryView` (`GET /api/patient/screening/summary/`) in `backend/accounts/views.py` and `backend/accounts/urls.py`:
    - Enforces `IsAuthenticated`, `PasswordChangeCompleted`, `IsPatient`, and CSRF.
    - Validates file presence, non-empty payload, and `10 MB` max size before forwarding `user_id=request.user.id` and `consent_record_id`.
    - Writes `AuditLog` (`action="screening_image_validated"`, `entity_type="eye_scan"`) on success and maps FastAPI unavailability to `503 ai_service_unavailable`.
    - `PatientScreeningSummaryView` queries `eye_scan` + `routing_logs` strictly scoped by `WHERE user_id = %s` inside a `transaction.atomic()` savepoint so isolated test databases without Alembic tables still return a clean empty summary.
- **Patient Module Frontend (`frontend/`)**:
  - Created `frontend/lib/api/screening.ts` (`validateScreeningImage`, `getPatientScreeningSummary`) using `apiFetch` (`credentials: "include"`, `X-CSRFToken`, `401 -> /login?reason=expired`, `403 password_change_required -> /change-password`).
  - Updated `frontend/components/patient/PatientShell.tsx` and `frontend/app/dashboard/[workspace]/page.tsx` so `Dashboard` (`/dashboard/patient`) and `Screening` (`/dashboard/patient/screening`) are live alongside `Doctors` (`/dashboard/patient/doctors`), while `Records`, `AI assistant`, and `Pharmacy` remain explicit Sprint 2 planned notices.
  - Created `frontend/app/dashboard/patient/page.tsx`, `frontend/components/patient/PatientDashboard.tsx`, and `PatientDashboard.module.css` displaying real patient greeting, real scan counts, latest modality status, recent scan list, and honest Sprint 2 notices (no fabricated DR grades).
  - Created `frontend/app/dashboard/patient/screening/page.tsx`, `frontend/components/patient/PatientScreeningFlow.tsx`, and `PatientScreeningFlow.module.css` implementing:
    - Step 1: `"Before we begin"` AI-assisted screening consent modal.
    - Step 2: `"Let's take a closer look"` capture step with Fundus / Front-eye tabs, drag-and-drop / file picker, live image preview, camera capture input, eye-side selection (`left`, `right`, `unknown`), and loading state.
    - Step 3: `"Quality comes first"` real API result view displaying detected modality, `eye_score`, probability breakdown, explicit `"pending_separate_validator"` quality notice, and SCR-04 routing status (`Model A` / `Model B` / blocked).

## Files touched
- `backend/config/settings.py`
- `backend/accounts/ai_client.py` (new)
- `backend/accounts/views.py`
- `backend/accounts/urls.py`
- `backend/accounts/tests.py`
- `frontend/lib/api/screening.ts` (new)
- `frontend/components/patient/PatientShell.tsx`
- `frontend/app/dashboard/[workspace]/page.tsx`
- `frontend/app/dashboard/patient/page.tsx` (new)
- `frontend/components/patient/PatientDashboard.tsx` (new)
- `frontend/components/patient/PatientDashboard.module.css` (new)
- `frontend/app/dashboard/patient/screening/page.tsx` (new)
- `frontend/components/patient/PatientScreeningFlow.tsx` (new)
- `frontend/components/patient/PatientScreeningFlow.module.css` (new)
- `docs/ai/worklog/2026-12-21-abdullah-ImageValidation-patient-screening.md` (new)

## How to run and verify
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.PatientScreeningIntegrationTests --verbosity=2`: passed (`4/4` OK on PostgreSQL `test_retara`).
- `cd frontend && npm run lint && npx next typegen && npx tsc --noEmit && npm run build`: verifying in final run.

## Decisions and assumptions
- Reused existing Django `accounts_user`, `accounts_consentrecord`, and `audit_log` tables plus Alembic-managed `eye_scan` and `routing_logs` tables; zero new Django or Alembic migrations added.
- Did not fabricate DR grades, Grad-CAM heatmaps, or image-quality scores; UI explicitly shows `pending_separate_validator` and `model_unavailable` where downstream models are pending.

## Problems met and how they were fixed
- Raw SQL `SELECT ... FROM eye_scan` inside `PatientScreeningSummaryView` aborted the outer `APITestCase` transaction when `eye_scan` was absent in `test_retara`; fixed by wrapping the query in `with transaction.atomic():` (savepoint).
- React Compiler ESLint (`react-hooks/set-state-in-effect`) flagged `setLoading(true)` inside `useEffect` in `PatientDashboard.tsx`; fixed by running the initial fetch directly inside `useEffect` and keeping `setLoading(true)` in the `Retry` handler.

## Open issues / next steps
- Install `onnxruntime` in `ai-services/.venv` (`pip install "onnxruntime>=1.20,<2"`) and run `bash scripts/dev.sh --with-ai` to test live end-to-end ONNX modality classification from the browser.
- Separate quality-validation service and disease-analysis models (Model A / Model B) remain pending Sprint 2 components.
