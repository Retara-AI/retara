# Retara AI Services (FastAPI)

FastAPI service for Retara eye-image modality validation (ONNX Runtime EfficientNet-B0) and SCR-04 modality-to-model routing.

> **Important Clinical Boundary**: Modality classification only confirms whether an uploaded image looks like a `fundus` or `front_eye` image (`eye_score >= 0.98924190`). Dedicated image-quality validation (blur, brightness, framing) and disease-analysis models (Model A for fundus, Model B for front-eye) are **pending separate components**. Accepted images are never marked clinically gradable or diagnostic.

## Architecture & Migration Ownership
- **Django (`backend/`)** owns authentication, users, roles, clinics, pharmacies, doctors, availability slots, and audit logs (`django_migrations`).
- **FastAPI (`ai-services/`)** owns AI inference, image validation, SCR-04 routing, and AI-specific tables (`ai_model`, `eye_scan`, `routing_logs`) managed via **Alembic** using a dedicated `alembic_version_ai` version table so Django and Alembic migrations never collide.
- **ERD Adaptation Notes**: `RetaraERD.pdf` defines `EYE_SCAN.patient_id -> PATIENT.id` and `consent_id -> CONSENT.id`. Because `patient` and `consent` tables do not exist yet in PostgreSQL (`accounts_user` and `accounts_consentrecord` exist instead), `eye_scan` uses nullable `user_id -> accounts_user.id` and `consent_record_id -> accounts_consentrecord.id`. `routing_logs` was added for SCR-04 because the ERD had no dedicated routing-log table.

## Project Structure
```text
ai-services/
├── alembic/
│   ├── env.py                  # Scoped to AI_OWNED_TABLES + alembic_version_ai
│   └── versions/
│       └── 0001_ai_tables.py   # ai_model, eye_scan, routing_logs
├── app/
│   ├── core/                   # config.py, database.py, exceptions.py
│   ├── models/
│   │   ├── ai_models.py        # AIModel, EyeScan, RoutingLog
│   │   └── retara_validator/   # retara_validator.onnx, config.json, README.txt, best_model.pth
│   ├── routers/images.py       # POST /api/v1/images/validate
│   ├── schemas/images.py       # Pydantic request/response contracts
│   ├── services/
│   │   ├── modality_validator.py
│   │   ├── routing.py          # SCR-04 Model A / Model B adapters & logging
│   │   ├── scan_pipeline.py    # Transactional validation + storage + routing
│   │   └── storage.py          # LocalImageStorage (no binaries in Postgres)
│   └── main.py
├── tests/test_ai_services.py
├── alembic.ini
├── Dockerfile
└── requirements.txt
```

## Setup & Commands

### 1. Install Dependencies
```bash
cd ai-services
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Start PostgreSQL
```bash
docker compose up -d db
```

### 3. Run Alembic Migrations
```bash
cd ai-services
.venv\Scripts\python.exe -m alembic upgrade head
```

### 4. Start FastAPI
```bash
cd ai-services
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001 --reload
```
OpenAPI/Swagger docs: `http://localhost:8001/docs`

### 5. Run Tests
```bash
cd ai-services
.venv\Scripts\python.exe -m pytest -v
```

## API Endpoints
- `GET /health` — Health check (verifies PostgreSQL `SELECT 1` and ONNX startup load status).
- `POST /api/v1/images/validate` — Multipart image upload (`file`, optional `user_id`, `consent_record_id`, `eye_side`, `source`, `device_model`).

### Example Accepted Response (`200 OK`)
```json
{
  "status": "success",
  "scan_id": 1,
  "modality": "fundus",
  "accepted": true,
  "eye_score": 0.9996,
  "threshold": 0.9892419,
  "probabilities": {
    "fundus": 0.9995,
    "front_eye": 0.0001,
    "face_or_selfie": 0.0,
    "non_eye": 0.0,
    "other_medical": 0.0
  },
  "quality_check": "pending_separate_validator",
  "screening_eligible": false,
  "reject_reason": null,
  "routing": {
    "request_id": "...",
    "modality": "fundus",
    "selected_destination": "model_a",
    "routing_status": "model_unavailable",
    "model_configured": false,
    "reason": "Model A (Fundus Disease Screening) is not configured yet."
  },
  "message": "Fundus modality accepted. Image quality validation is pending."
}
```

## Environment Variables
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`
- `AI_DATABASE_URL` (optional explicit SQLAlchemy URL override)
- `MAX_UPLOAD_BYTES` (default `10485760`)
- `UPLOAD_STORAGE_DIR` (default `storage/uploads`)
- `CORS_ALLOWED_ORIGINS`

## Current Limitations
- Image-quality validation (`quality_score`) is pending a separate validator; `quality_check` is always `"pending_separate_validator"` and `screening_eligible` is always `false`.
- Disease-analysis models (`Model A` for fundus, `Model B` for front-eye) are not yet integrated and use explicit unconfigured adapters (`routing_status: "model_unavailable"`).
