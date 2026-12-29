# Front-Eye Suitability Validation & Patient UX Improvements
- Date: 2026-12-29
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `main` (uncommitted)

## What I changed
- **Front-Eye Suitability Validator (`ai-services/app/services/front_eye_suitability.py`)**:
  - Implemented `FrontEyeSuitabilityValidator` using local OpenCV Haar cascades (`haarcascade_frontalface_default.xml`, `haarcascade_eye.xml`, `haarcascade_eye_tree_eyeglasses.xml`), anatomical iris/pupil openness evaluation, tight close-up contour fallback (`_detect_closeup_eye`), and multi-panel collage/seam detection (`_detect_collage_seams`).
  - Returns `authenticity_status="not_verified"` honestly because no reliable lightweight local AI-generated image detector is included.
- **Patient-Facing Messaging (`ai-services/app/services/patient_messages.py`)**:
  - Maps technical IQA and suitability reasons into calm, non-technical patient-facing guidance (`to_patient_quality_reasons`), while keeping detailed diagnostics in backend logs.
- **Pipeline, Lifecycle & Schema (`ai-services/app/services/scan_pipeline.py`, `app/main.py`, `app/routers/images.py`, `app/schemas/images.py`, `app/services/quality_policy.py`)**:
  - Front-eye flow: modality classifier -> `FrontEyeSuitabilityValidator` -> `FrontEyeQualityAdapter` -> quality policy -> SCR-04 routing.
  - Fundus flow (`fundus -> FundusQualityValidator -> routing`) left untouched.
- **Frontend Patient Screening UX (`frontend/components/patient/PatientScreeningFlow.tsx`, `frontend/lib/api/screening.ts`)**:
  - Removed technical jargon (probabilities, threshold %, Laplacian/Tenengrad metrics, ONNX/SCR-04 labels) from patient UI.
  - Fixed duplicate/stale error states by clearing `result` and `errorMessage` on file selection and submission, and rendering a single contextual result/error banner.
  - Updated processing stage labels to plain patient language while preserving Retara's CSS tokens and `prefers-reduced-motion` support.

## Files touched
- `ai-services/app/services/front_eye_suitability.py` (new)
- `ai-services/app/services/patient_messages.py` (new)
- `ai-services/app/services/quality_policy.py`
- `ai-services/app/services/scan_pipeline.py`
- `ai-services/app/schemas/images.py`
- `ai-services/app/routers/images.py`
- `ai-services/app/main.py`
- `ai-services/tests/test_ai_services.py`
- `frontend/lib/api/screening.ts`
- `frontend/components/patient/PatientScreeningFlow.tsx`
- `docs/ai/worklog/2026-12-29-abdullah-front-eye-suitability-patient-ux.md` (new)

## How to run and verify
- `cd ai-services && .venv\Scripts\python.exe -m pytest -v`: **`16 passed`** (`6.93s`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.PatientScreeningIntegrationTests --verbosity=2`: **`4/4` passed**.
- `cd frontend && npm run lint && npx next typegen && npx tsc --noEmit && npm run build`: **all passed** (`29/29` routes).

## Decisions and assumptions
- Chose local OpenCV Haar cascades + anatomical contour/seam heuristics over external paid APIs or heavy transformer models so inference runs fast on CPU inside FastAPI with zero extra packages beyond `opencv-python-headless`.
- AI-generated image authenticity is explicitly marked `authenticity_status="not_verified"`.

## Open issues / next steps
- Test against real-world smartphone datasets (open eye, closed eye, collages, AI-generated eyes) during staging QA to tune Haar/contour edge cases if needed.
