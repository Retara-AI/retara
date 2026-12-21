# RET-77 / ImageValidation — Sequence Diagrams

## 1. End-to-End Eye Image Validation & SCR-04 Modality Routing

This diagram shows the full authenticated flow from the Patient Screening UI (`/dashboard/patient/screening`) through the Django API proxy (`backend/`) to FastAPI (`ai-services/`) and PostgreSQL.

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant FE as Next.js UI<br/>(/dashboard/patient/screening)
    participant DJ as Django API<br/>(/api/patient/screening/validate/)
    participant AI as FastAPI Service<br/>(/api/v1/images/validate)
    participant ONNX as ONNX Validator<br/>(EfficientNet-B0)
    participant DB as PostgreSQL<br/>(eye_scan, routing_logs, audit_log)

    P->>FE: Accept "Before we begin" consent & select image
    FE->>FE: Validate file type/size & render local preview
    P->>FE: Click "Continue to quality check"

    FE->>DJ: POST /api/patient/screening/validate/<br/>(Session Cookie + X-CSRFToken + multipart file)
    DJ->>DJ: Verify IsAuthenticated, IsPatient, PasswordChangeCompleted & CSRF
    DJ->>DJ: Check non-empty file <= 10 MB & fetch ConsentRecord

    DJ->>AI: POST /api/v1/images/validate<br/>(file, user_id, consent_record_id, eye_side, source)
    AI->>AI: Decode image, apply EXIF transpose & convert to RGB (224x224)
    AI->>ONNX: Run inference (CPUExecutionProvider)
    ONNX-->>AI: 5 raw logits -> softmax probabilities & eye_score

    AI->>AI: Save image bytes to LocalImageStorage (storage/uploads/)
    AI->>DB: Insert EyeScan record (eye_scan)

    alt eye_score >= 0.9892419 (Accepted)
        alt modality == "fundus"
            AI->>AI: SCR-04 Route -> Model A (unconfigured adapter)
            AI->>DB: Insert RoutingLog (destination=model_a, status=model_unavailable)
        else modality == "front_eye"
            AI->>AI: SCR-04 Route -> Model B (unconfigured adapter)
            AI->>DB: Insert RoutingLog (destination=model_b, status=model_unavailable)
        end
    else eye_score < 0.9892419 (Rejected)
        AI->>AI: Block disease models (no adapter called)
        AI->>DB: Insert RoutingLog (destination=none, status=rejected)
    end

    AI-->>DJ: 200 OK (modality, accepted, eye_score, quality_check=pending, routing)
    DJ->>DB: Insert AuditLog (action="screening_image_validated")
    DJ-->>FE: 200 OK (sanitized JSON payload)
    FE-->>P: Render "Quality comes first" result & routing status
```

---

## 2. Authentication, Validation & Service Failure Paths

```mermaid
sequenceDiagram
    autonumber
    actor U as User / Client
    participant DJ as Django API<br/>(/api/patient/screening/validate/)
    participant AI as FastAPI Service<br/>(/api/v1/images/validate)

    alt Unauthenticated or missing/invalid CSRF
        U->>DJ: POST /api/patient/screening/validate/
        DJ-->>U: 401 not_authenticated / 403 CSRF failed
    else Non-patient role (e.g. doctor, clinic_admin)
        U->>DJ: POST /api/patient/screening/validate/
        DJ-->>U: 403 forbidden
    else Corrupted or unsupported file
        U->>DJ: POST /api/patient/screening/validate/
        DJ->>AI: Forward multipart file
        AI-->>DJ: 400 corrupted_image / 415 unsupported_media_type
        DJ-->>U: 400 / 415 safe JSON error
    else FastAPI service offline or timeout
        U->>DJ: POST /api/patient/screening/validate/
        DJ->>AI: Forward multipart file (connection error)
        DJ-->>U: 503 ai_service_unavailable
    end
```
