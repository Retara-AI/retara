# RET-77 - FastAPI AI Services, Alembic Schema, Modality Validation & SCR-04 Routing
- Date: 2026-12-21
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `main` (uncommitted; ready for branch/PR)

## What I changed
- **Preserved Django `backend/`**: Left all Django models, auth, roles, clinics, doctors, and `django_migrations` untouched.
- **Database & Alembic Migration Ownership (`ai-services/`)**:
  - Configured SQLAlchemy 2 + Alembic in `ai-services/app/core/database.py`, `ai-services/alembic.ini`, and `ai-services/alembic/env.py` using a dedicated `alembic_version_ai` table and `AI_OWNED_TABLES = {"ai_model", "eye_scan", "routing_logs"}` (`include_object` skips external Django tables).
  - Created `ai-services/alembic/versions/0001_ai_tables.py` for `ai_model`, `eye_scan` (with nullable FKs to `accounts_user.id` and `accounts_consentrecord.id`), and `routing_logs` (approved SCR-04 addition).
- **Modality Validation (`POST /api/v1/images/validate`)**:
  - Implemented `ONNXModalityValidator` (`ai-services/app/services/modality_validator.py`) reading `ai-services/app/models/retara_validator/config.json` and loading `retara_validator.onnx` once at FastAPI startup (`CPUExecutionProvider`).
  - Validates MIME type (`image/jpeg`, `image/png`, `image/webp`), max size (`10 MB`), safe Pillow decode, EXIF orientation transpose, RGB conversion, `224x224` resize, ImageNet normalization, softmax over `["face_or_selfie", "front_eye", "fundus", "non_eye", "other_medical"]`, and `eye_score = P(fundus) + P(front_eye)` against threshold `0.9892419`.
  - Always returns `quality_check: "pending_separate_validator"` and `screening_eligible: false` for accepted images.
  - Stores uploaded bytes in `LocalImageStorage` (`ai-services/app/services/storage.py`) and rolls back/cleans up files if DB persistence fails.
- **SCR-04 Routing Service (`ai-services/app/services/routing.py`)**:
  - Routes `fundus` -> `model_a` and `front_eye` -> `model_b` via `DiseaseModelAdapter` (`UnconfiguredDiseaseModelAdapter` until Model A / Model B weights are provided).
  - Blocks rejected images (`selected_destination="none"`, `routing_status="rejected"`) from reaching disease models and records every decision in `routing_logs`.
- **Docker, Env, Tests & Docs**:
  - Added `ai-services/Dockerfile`, `ai-services/.gitignore`, `ai-services/README.md`, `ai-services/tests/test_ai_services.py`, and updated `docker-compose.yml`, `.env.example`, and `docs/ai/DECISIONS.md` (`D-018`).

## Files touched
- `ai-services/requirements.txt`
- `ai-services/alembic.ini` (new)
- `ai-services/alembic/env.py` (new)
- `ai-services/alembic/script.py.mako` (new)
- `ai-services/alembic/versions/0001_ai_tables.py` (new)
- `ai-services/app/core/config.py` (new)
- `ai-services/app/core/database.py` (new)
- `ai-services/app/core/exceptions.py` (new)
- `ai-services/app/models/__init__.py` (new)
- `ai-services/app/models/ai_models.py` (new)
- `ai-services/app/schemas/images.py` (new)
- `ai-services/app/services/storage.py` (new)
- `ai-services/app/services/modality_validator.py` (new)
- `ai-services/app/services/routing.py` (new)
- `ai-services/app/services/scan_pipeline.py` (new)
- `ai-services/app/routers/images.py` (new)
- `ai-services/app/main.py`
- `ai-services/tests/test_ai_services.py` (new)
- `ai-services/Dockerfile` (new)
- `ai-services/.gitignore` (new)
- `ai-services/README.md` (new)
- `docker-compose.yml`
- `.env.example`
- `docs/ai/DECISIONS.md`
- `docs/ai/worklog/2026-12-21-abdullah-RET-77-ai-services-validation-routing.md` (new)

## How to run and verify
- `cd ai-services && .venv\Scripts\python.exe -m alembic upgrade head`: created `ai_model`, `eye_scan`, `routing_logs`, and `alembic_version_ai`.
- `cd ai-services && .venv\Scripts\python.exe -m alembic check`: `No new upgrade operations detected.`
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: `No changes detected` (Django migrations unaffected).
- `cd ai-services && .venv\Scripts\python.exe -m pytest -v`: `9 passed, 1 skipped` (`test_real_onnx_session_if_available` skipped until `onnxruntime` is installed).

## Decisions and assumptions
- Recorded `D-018` in `docs/ai/DECISIONS.md`: `eye_scan.user_id` and `eye_scan.consent_record_id` reference `accounts_user.id` and `accounts_consentrecord.id` because Sprint 2 `patient` and `consent` tables are not in PostgreSQL yet.
- Added `routing_logs` via Alembic for SCR-04 since `RetaraERD.pdf` had no dedicated routing-log table.

## Problems met and how they were fixed
- Slow download speed prevented installing `onnxruntime` in the agent shell; installed all other dependencies (`sqlalchemy`, `alembic`, `psycopg[binary]`, `pillow`, `numpy`, `pydantic-settings`, `python-multipart`, `pytest`, `httpx`) and provided the exact `pip install onnxruntime` command for the user to run locally.

## Open issues / next steps
- Install `onnxruntime` in `ai-services/.venv` (`cd ai-services && .venv\Scripts\python.exe -m pip install "onnxruntime>=1.20,<2"`) and re-run `pytest -v` so `test_real_onnx_session_if_available` runs against `retara_validator.onnx`.
- Future tickets: image-quality validator (`quality_score`) and disease-analysis models (Model A for fundus, Model B for front-eye).
