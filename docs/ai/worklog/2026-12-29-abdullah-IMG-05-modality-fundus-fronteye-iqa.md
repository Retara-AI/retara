# IMG-05 - Integrate Modality Validator, Fundus IQA & Front-Eye IQA
- Date: 2026-12-29
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `main` (uncommitted)

## What I changed
- **Central quality policy (`ai-services/app/services/quality_policy.py`)**:
  - Maps `GOOD` -> accept (`screening_eligible=True`), `USABLE` -> accept with warning (`screening_eligible=True` + patient warning), `REJECT` -> reject (`screening_eligible=False`).
- **Fundus IQA service (`ai-services/app/services/fundus_quality_check.py`)**:
  - Loads `app/models/fundus_quality_check/retara_fundus_iqa.onnx` once at FastAPI startup (`CPUExecutionProvider`) using `preprocessing.json`.
  - Preprocessing: RGB conversion, aspect-ratio-preserving black `SquarePad`, `224x224` Bicubic resize, `[0, 1]` float32 scaling, ImageNet normalization, NCHW layout, softmax over `{0: Good, 1: Usable, 2: Reject}`.
- **Front-Eye IQA adapter (`ai-services/app/services/front_eye_quality_check.py`)**:
  - Thin adapter importing `assess_front_eye_quality` from `app/models/fronteye_quality_check/retara_front_eye_iqa.py` without altering thresholds or algorithm.
  - Safely normalizes `Reasons` whether returned as semicolon-separated `str` or `list[str]`, extracts OpenCV metrics, does not invent probabilities, and cleans up any temporary files in `finally`.
- **Pipeline, lifecycle & API schema (`ai-services/app/services/scan_pipeline.py`, `app/main.py`, `app/routers/images.py`, `app/schemas/images.py`, `app/core/config.py`, `app/services/storage.py`)**:
  - Order: decode/validate -> modality classifier -> if modality rejected, stop -> if `fundus`, run fundus IQA; if `front_eye`, run front-eye IQA -> evaluate policy -> if `REJECT`, mark `quality_rejected` and stop before disease routing -> if `GOOD`/`USABLE`, mark `screening_eligible=True` and invoke `ModalityRoutingService` (`model_a` / `model_b`, currently `model_unavailable`).
  - Extended `GET /health` with `fundus_iqa_loaded` and `front_eye_iqa_ready` and `ImageValidationResponse` with `quality_status`, `quality_label`, `quality_accepted`, `quality_warning`, `quality_probabilities` (fundus only), `quality_metrics` (front-eye only), and `quality_reasons`.
  - Added `opencv-python-headless>=4.10,<5` to `ai-services/requirements.txt`.
- **Django & Frontend (`backend/accounts/views.py`, `frontend/lib/api/screening.ts`, `frontend/components/patient/PatientScreeningFlow.tsx`, `PatientScreeningFlow.module.css`)**:
  - Added `quality_status` and `screening_eligible` to Django `AuditLog` entries on `POST /api/patient/screening/validate/`.
  - Updated `PatientScreeningFlow` preserving Retara's CSS tokens and adding `LazyMotion` multi-stage inspection animation (with `prefers-reduced-motion` support) and `GOOD` / `USABLE` / `REJECT` quality result cards.

## Files touched
- `ai-services/requirements.txt`
- `ai-services/app/core/config.py`
- `ai-services/app/services/storage.py`
- `ai-services/app/services/quality_policy.py` (new)
- `ai-services/app/services/fundus_quality_check.py` (new)
- `ai-services/app/services/front_eye_quality_check.py` (new)
- `ai-services/app/services/scan_pipeline.py`
- `ai-services/app/schemas/images.py`
- `ai-services/app/routers/images.py`
- `ai-services/app/main.py`
- `ai-services/tests/test_ai_services.py`
- `backend/accounts/views.py`
- `frontend/lib/api/screening.ts`
- `frontend/components/patient/PatientScreeningFlow.tsx`
- `frontend/components/patient/PatientScreeningFlow.module.css`
- `docs/ai/worklog/2026-12-29-abdullah-IMG-05-modality-fundus-fronteye-iqa.md` (new)

## How to run and verify
- `cd ai-services && .venv\Scripts\python.exe -m pytest -v`: `13 passed` (including `test_real_onnx_sessions_load_and_infer`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.PatientScreeningIntegrationTests --verbosity=2`: `4/4` passed.
- `cd frontend && npm run lint && npx next typegen && npx tsc --noEmit && npm run build`: ran after final edits.

## Decisions and assumptions
- Reused `EyeScan.quality_score` without adding new tables or Alembic migrations.
- Front-eye IQA uses the stored file path from `LocalImageStorage` and returns `quality_probabilities = null` (no invented probabilities).

## Problems met and how they were fixed
- `opencv-python-headless` download stalled in the agent shell; `FrontEyeQualityAdapter` tests ran against mocked `assess_front_eye_quality`, and the `pip install "opencv-python-headless>=4.10,<5"` command is documented for local live execution.

## Open issues / next steps
- Install `opencv-python-headless>=4.10,<5` in `ai-services/.venv` before running live front-eye OpenCV inference.
- Disease-analysis Model A (fundus) and Model B (front-eye) remain pending separate tickets.
