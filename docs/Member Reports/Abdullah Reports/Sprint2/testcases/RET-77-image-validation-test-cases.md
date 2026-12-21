# RET-77 / ImageValidation — Test Cases

- **Member**: Abdullah Javed
- **Branch**: `ImageValidation`
- **Scope**: FastAPI AI Services (`ai-services/`), Django Proxy (`backend/`), and Patient Screening UI (`frontend/`).

## 1. FastAPI AI Services & SCR-04 Routing (`ai-services/tests/test_ai_services.py`)

| Test ID | Scenario | Preconditions / Input | Expected Result | Status |
|---|---|---|---|---|
| `AI-TC-01` | Health check & PostgreSQL connection | FastAPI app started; PostgreSQL running | `GET /health` returns `200 OK` with `database: "ok"` and `SELECT 1` succeeds | Passed |
| `AI-TC-02` | Corrupted image rejection | Upload invalid bytes with `image/jpeg` MIME | Returns `400` (`code: "corrupted_image"`); no `EyeScan` or `RoutingLog` created | Passed |
| `AI-TC-03` | Unsupported media type rejection | Upload `notes.txt` (`text/plain`) | Returns `415` (`code: "unsupported_media_type"`) | Passed |
| `AI-TC-04` | File size limit enforcement | Upload image exceeding `MAX_UPLOAD_BYTES` | Returns `413` (`code: "file_too_large"`) | Passed |
| `AI-TC-05` | EXIF orientation & RGB preprocessing | `100x200` RGBA PNG with EXIF Orientation `6` | Transposed to `200x100` RGB, resized to `(1, 3, 224, 224)` `float32` tensor | Passed |
| `AI-TC-06` | Fundus classification & Model A routing | Valid PNG with high `fundus` logit (`eye_score >= 0.9892419`) | `modality="fundus"`, `accepted=True`, `quality_check="pending_separate_validator"`, `screening_eligible=False`, `routing.selected_destination="model_a"`, `EyeScan` + `RoutingLog` persisted | Passed |
| `AI-TC-07` | Front-eye classification & Model B routing | Valid JPEG with high `front_eye` logit | `modality="front_eye"`, `accepted=True`, `routing.selected_destination="model_b"`, `RoutingLog` persisted | Passed |
| `AI-TC-08` | Non-eye & threshold rejection | Logits for `non_eye` or borderline `eye_score < 0.9892419` | `modality="reject"`, `accepted=False`, `reject_reason="not_eye"`, `routing.selected_destination="none"`, `routing_status="rejected"`, Model A & B `analyze()` never called | Passed |
| `AI-TC-09` | Configured Model A / B adapter routing | Mocked `ModelA` and `ModelB` with `is_configured=True` | Fundus invokes only `ModelA.analyze()`; front-eye invokes only `ModelB.analyze()`; `routing_status="routed"` | Passed |
| `AI-TC-10` | Live ONNX Runtime session inference | `onnxruntime` installed in `.venv` | Loads `retara_validator.onnx` (`CPUExecutionProvider`) and returns valid probabilities | Skipped until `onnxruntime` is installed |

---

## 2. Django Proxy, Auth, CSRF & Audit (`backend/accounts/tests.py`)

| Test ID | Scenario | Preconditions / Input | Expected Result | Status |
|---|---|---|---|---|
| `DJ-TC-01` | Unauthenticated access blocked | Anonymous `GET /api/patient/screening/summary/` | Returns `401 not_authenticated` | Passed |
| `DJ-TC-02` | Non-patient role blocked | Authenticated `doctor` calling summary or validate endpoint | Returns `403 forbidden` | Passed |
| `DJ-TC-03` | CSRF protection enforced | Authenticated `patient` `POST /api/patient/screening/validate/` without `X-CSRFToken` | Returns `403` CSRF rejection | Passed |
| `DJ-TC-04` | Valid patient upload & AuditLog | Authenticated `patient` with CSRF + `eye_side="left"` | Forwards `user_id`, `consent_record_id`, `eye_side` to FastAPI; creates `AuditLog` (`action="screening_image_validated"`); returns `200 OK` | Passed |
| `DJ-TC-05` | FastAPI unavailable handling | `forward_image_validation` raises `AIServiceUnavailableError` | Returns `503` (`code: "ai_service_unavailable"`) without exposing internal URLs or stack traces | Passed |
| `DJ-TC-06` | Patient summary ownership | Authenticated `patient` `GET /api/patient/screening/summary/` | Returns `200 OK` with `total_scans`, `accepted_scans`, `rejected_scans`, `recent_scans` scoped to `request.user.id` | Passed |

---

## 3. Frontend Patient Module (`frontend/`)

| Test ID | Scenario | Steps | Expected Result | Verification |
|---|---|---|---|---|
| `FE-TC-01` | Patient Dashboard route | Sign in as `dev_patient` and visit `/dashboard/patient` | `PatientDashboard` renders greeting, real scan KPIs, `+ New screening`, and Sprint 2 notices | Build & TypeScript passed; manual browser check |
| `FE-TC-02` | Consent gate before capture | Open `/dashboard/patient/screening` | `"Before we begin"` modal blocks continuing until consent checkbox is checked; `"Not now"` returns to `/dashboard/patient` | Build & TypeScript passed; manual browser check |
| `FE-TC-03` | Image preview & client validation | Select invalid file (`.txt`) or valid JPG/PNG/WEBP | Invalid MIME shows error alert; valid image renders preview, file size, and enables `"Continue to quality check ->"` | Build & TypeScript passed; manual browser check |
| `FE-TC-04` | Validation & routing result display | Submit valid image in Capture step | Shows loading state, then Step 3 `"Quality comes first"` with modality badge, `eye_score`, probabilities, `pending_separate_validator` notice, and SCR-04 routing destination | Build & TypeScript passed; manual browser check with FastAPI running |
| `FE-TC-05` | Static & production build checks | Run `npm run lint`, `npx tsc --noEmit`, `npm run build` | `0` ESLint errors, `0` TS errors, `27/27` routes built cleanly | Passed |
