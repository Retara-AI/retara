from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import PayloadTooLargeError
from app.models.ai_models import AIModel, EyeScan
from app.schemas.images import ImageValidationResponse, ModalityProbabilities, RoutingResultSchema
from app.services.modality_validator import (
    ONNXModalityValidator,
    decode_and_validate_image,
)
from app.services.routing import ModalityRoutingService
from app.services.storage import LocalImageStorage


def get_or_create_validator_model_record(
    db: Session,
    validator: ONNXModalityValidator,
) -> AIModel:
    stmt = select(AIModel).where(
        AIModel.name == validator.config.model_name,
        AIModel.version == validator.config.version,
    )
    record = db.scalar(stmt)
    if record is not None:
        return record

    record = AIModel(
        name=validator.config.model_name,
        version=validator.config.version,
        task="eye_validation",
        weights_storage_key="app/models/retara_validator/retara_validator.onnx",
        weights_sha256=validator.weights_sha256 or ("0" * 64),
        is_active=True,
    )
    db.add(record)
    db.flush()
    return record


def process_image_validation(
    *,
    db: Session,
    settings: Settings,
    validator: ONNXModalityValidator,
    routing_service: ModalityRoutingService,
    storage: LocalImageStorage,
    raw_bytes: bytes,
    declared_mime_type: str | None,
    original_filename: str | None,
    user_id: int | None = None,
    consent_record_id: int | None = None,
    eye_side: str = "unknown",
    source: str = "upload",
    device_model: str | None = None,
) -> ImageValidationResponse:
    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds maximum allowed size of {settings.MAX_UPLOAD_BYTES} bytes."
        )

    decoded = decode_and_validate_image(
        raw_bytes=raw_bytes,
        declared_mime_type=declared_mime_type,
        allowed_mime_types=settings.ALLOWED_IMAGE_MIME_TYPES,
    )
    prediction = validator.predict(decoded.rgb_image)
    stored = storage.save(
        data=raw_bytes,
        mime_type=decoded.mime_type,
        original_filename=original_filename,
    )

    try:
        model_record = get_or_create_validator_model_record(db, validator)
        scan = EyeScan(
            user_id=user_id,
            consent_record_id=consent_record_id,
            storage_key=stored.storage_key,
            sha256=stored.sha256,
            image_type=prediction.modality if prediction.accepted else None,
            eye_side=eye_side,
            source=source,
            device_model=device_model,
            mime_type=decoded.mime_type,
            file_size_bytes=stored.file_size_bytes,
            width_px=decoded.width_px,
            height_px=decoded.height_px,
            validation_status="accepted" if prediction.accepted else "rejected",
            validation_label=prediction.modality if prediction.accepted else "not_eye",
            validation_confidence=prediction.eye_score,
            validation_model_id=model_record.id,
            reject_reason=prediction.reject_reason,
            quality_score=None,
        )
        db.add(scan)
        db.flush()

        routing_decision = routing_service.route_and_log(
            db,
            modality=prediction.modality,
            scan_id=scan.id,
            storage_key=stored.storage_key,
        )
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(stored.storage_key)
        raise

    if prediction.accepted:
        label_title = "Fundus" if prediction.modality == "fundus" else "Front-eye"
        message = f"{label_title} modality accepted. Image quality validation is pending."
        resp_status = "success"
    else:
        message = (
            "Image rejected: eye modality score is below the acceptance threshold "
            f"({prediction.eye_score:.4f} < {prediction.threshold:.4f})."
        )
        resp_status = "rejected"

    return ImageValidationResponse(
        status=resp_status,
        scan_id=scan.id,
        modality=prediction.modality,  # type: ignore[arg-type]
        accepted=prediction.accepted,
        eye_score=round(prediction.eye_score, 6),
        threshold=prediction.threshold,
        probabilities=ModalityProbabilities(**prediction.probabilities),
        quality_check="pending_separate_validator",
        screening_eligible=False,
        reject_reason=prediction.reject_reason,
        routing=RoutingResultSchema(
            request_id=routing_decision.request_id,
            modality=routing_decision.modality,  # type: ignore[arg-type]
            selected_destination=routing_decision.selected_destination,  # type: ignore[arg-type]
            routing_status=routing_decision.routing_status,  # type: ignore[arg-type]
            model_configured=routing_decision.model_configured,
            reason=routing_decision.reason,
            created_at=routing_decision.created_at,
        ),
        message=message,
    )
