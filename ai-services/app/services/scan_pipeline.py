from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ModelUnavailableError, PayloadTooLargeError
from app.models.ai_models import AIModel, EyeScan
from app.schemas.images import (
    ImageValidationResponse,
    ModalityProbabilities,
    RoutingResultSchema,
)
from app.services.front_eye_quality_check import FrontEyeQualityAdapter
from app.services.front_eye_suitability import FrontEyeSuitabilityValidator
from app.services.fundus_quality_check import FundusQualityValidator
from app.services.modality_validator import (
    ONNXModalityValidator,
    decode_and_validate_image,
)
from app.services.patient_messages import to_patient_quality_reasons
from app.services.quality_policy import evaluate_quality_decision
from app.services.routing import ModalityRoutingService
from app.services.storage import LocalImageStorage

logger = logging.getLogger("retara.ai")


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
    fundus_iqa: FundusQualityValidator,
    front_eye_iqa: FrontEyeQualityAdapter,
    routing_service: ModalityRoutingService,
    storage: LocalImageStorage,
    raw_bytes: bytes,
    declared_mime_type: str | None,
    original_filename: str | None,
    front_eye_suitability: FrontEyeSuitabilityValidator | None = None,
    user_id: int | None = None,
    consent_record_id: int | None = None,
    eye_side: str = "unknown",
    source: str = "upload",
    device_model: str | None = None,
) -> ImageValidationResponse:
    # STEP 1: Validate size and decode image (EXIF + RGB)
    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds maximum allowed size of {settings.MAX_UPLOAD_BYTES} bytes."
        )

    decoded = decode_and_validate_image(
        raw_bytes=raw_bytes,
        declared_mime_type=declared_mime_type,
        allowed_mime_types=settings.ALLOWED_IMAGE_MIME_TYPES,
    )

    # STEP 2: Run existing modality classifier
    prediction = validator.predict(decoded.rgb_image)
    stored = storage.save(
        data=raw_bytes,
        mime_type=decoded.mime_type,
        original_filename=original_filename,
    )

    try:
        model_record = get_or_create_validator_model_record(db, validator)

        # STEP 3: If modality is rejected, stop before quality checks and disease routing
        if not prediction.accepted:
            scan = EyeScan(
                user_id=user_id,
                consent_record_id=consent_record_id,
                storage_key=stored.storage_key,
                sha256=stored.sha256,
                image_type=None,
                eye_side=eye_side,
                source=source,
                device_model=device_model,
                mime_type=decoded.mime_type,
                file_size_bytes=stored.file_size_bytes,
                width_px=decoded.width_px,
                height_px=decoded.height_px,
                validation_status="rejected",
                validation_label="not_eye",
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

            return ImageValidationResponse(
                status="rejected",
                scan_id=scan.id,
                modality="reject",
                accepted=False,
                eye_score=round(prediction.eye_score, 6),
                threshold=prediction.threshold,
                probabilities=ModalityProbabilities(**prediction.probabilities),
                quality_check="not_applicable",
                quality_status=None,
                quality_label=None,
                quality_accepted=None,
                quality_warning=None,
                quality_probabilities=None,
                quality_metrics=None,
                quality_reasons=[],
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
                message="Please upload a clear photograph of your eye.",
            )

        # STEP 4 / STEP 5: Run modality-specific quality check (fail closed on errors)
        quality_probs: dict[str, float] | None = None
        quality_metrics: dict[str, str | float] | None = None
        quality_score: float | None = None

        if prediction.modality == "fundus":
            fundus_q = fundus_iqa.assess(decoded.rgb_image)
            raw_quality_status = fundus_q.status
            quality_label = fundus_q.label
            quality_reasons = to_patient_quality_reasons(fundus_q.reasons)
            quality_probs = {k: round(v, 6) for k, v in fundus_q.probabilities.items()}
            quality_score = fundus_q.score
        else:
            if front_eye_suitability is None:
                raise ModelUnavailableError(
                    "Front-eye suitability validator is currently unavailable."
                )
            stored_path = storage.resolve_path(stored.storage_key)
            suitability = front_eye_suitability.assess_path(stored_path)
            logger.info(
                "Front-eye suitability: status=%s eye_count=%d open=%d collage=%s reason=%s",
                suitability.status,
                suitability.eye_count,
                suitability.open_eye_count,
                suitability.collage_detected,
                suitability.diagnostic_reason,
            )
            if not suitability.suitable:
                scan = EyeScan(
                    user_id=user_id,
                    consent_record_id=consent_record_id,
                    storage_key=stored.storage_key,
                    sha256=stored.sha256,
                    image_type=prediction.modality,
                    eye_side=eye_side,
                    source=source,
                    device_model=device_model,
                    mime_type=decoded.mime_type,
                    file_size_bytes=stored.file_size_bytes,
                    width_px=decoded.width_px,
                    height_px=decoded.height_px,
                    validation_status="rejected",
                    validation_label=prediction.modality,
                    validation_confidence=prediction.eye_score,
                    validation_model_id=model_record.id,
                    reject_reason=suitability.reason_code or "suitability_rejected",
                    quality_score=None,
                )
                db.add(scan)
                db.commit()

                friendly_msg = (
                    suitability.patient_message
                    or "Please upload a clear photograph of your eye."
                )
                return ImageValidationResponse(
                    status="rejected",
                    scan_id=scan.id,
                    modality="front_eye",
                    accepted=True,
                    eye_score=round(prediction.eye_score, 6),
                    threshold=prediction.threshold,
                    probabilities=ModalityProbabilities(**prediction.probabilities),
                    quality_check="completed",
                    quality_status="REJECT",
                    quality_label="Reject",
                    quality_accepted=False,
                    quality_warning=None,
                    quality_probabilities=None,
                    quality_metrics=None,
                    quality_reasons=[friendly_msg],
                    screening_eligible=False,
                    reject_reason=suitability.reason_code or "suitability_rejected",
                    authenticity_status=suitability.authenticity_status,
                    routing=None,
                    message=friendly_msg,
                )

            front_q = front_eye_iqa.assess_path(stored_path)
            logger.info(
                "Front-eye IQA: result=%s metrics=%s reasons=%s",
                front_q.status,
                front_q.metrics,
                front_q.reasons,
            )
            raw_quality_status = front_q.status
            quality_label = front_q.label
            quality_reasons = to_patient_quality_reasons(front_q.reasons)
            quality_metrics = front_q.metrics

        # STEP 6: Central quality decision policy
        decision = evaluate_quality_decision(raw_quality_status)

        # STEP 7: Quality REJECT stops before disease routing
        if not decision.quality_accepted:
            scan = EyeScan(
                user_id=user_id,
                consent_record_id=consent_record_id,
                storage_key=stored.storage_key,
                sha256=stored.sha256,
                image_type=prediction.modality,
                eye_side=eye_side,
                source=source,
                device_model=device_model,
                mime_type=decoded.mime_type,
                file_size_bytes=stored.file_size_bytes,
                width_px=decoded.width_px,
                height_px=decoded.height_px,
                validation_status="rejected",
                validation_label=prediction.modality,
                validation_confidence=prediction.eye_score,
                validation_model_id=model_record.id,
                reject_reason="quality_rejected",
                quality_score=quality_score,
            )
            db.add(scan)
            db.commit()

            reason_summary = (
                quality_reasons[0]
                if quality_reasons
                else "Please upload a clear photograph of your eye."
            )
            return ImageValidationResponse(
                status="rejected",
                scan_id=scan.id,
                modality=prediction.modality,  # type: ignore[arg-type]
                accepted=True,
                eye_score=round(prediction.eye_score, 6),
                threshold=prediction.threshold,
                probabilities=ModalityProbabilities(**prediction.probabilities),
                quality_check="completed",
                quality_status=decision.quality_status,
                quality_label=quality_label,
                quality_accepted=False,
                quality_warning=None,
                quality_probabilities=quality_probs,
                quality_metrics=quality_metrics,
                quality_reasons=quality_reasons,
                screening_eligible=False,
                reject_reason="quality_rejected",
                routing=None,
                message=reason_summary,
            )

        # STEP 8 / 9 / 10: Quality GOOD or USABLE -> continue to routing service
        scan = EyeScan(
            user_id=user_id,
            consent_record_id=consent_record_id,
            storage_key=stored.storage_key,
            sha256=stored.sha256,
            image_type=prediction.modality,
            eye_side=eye_side,
            source=source,
            device_model=device_model,
            mime_type=decoded.mime_type,
            file_size_bytes=stored.file_size_bytes,
            width_px=decoded.width_px,
            height_px=decoded.height_px,
            validation_status="accepted",
            validation_label=prediction.modality,
            validation_confidence=prediction.eye_score,
            validation_model_id=model_record.id,
            reject_reason=None,
            quality_score=quality_score,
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

    if decision.quality_status == "USABLE":
        message = (
            decision.warning_message
            or "Your image can be used, though a clearer photo in even lighting may give better results."
        )
    else:
        message = "Your image looks clear enough for the next screening step."

    return ImageValidationResponse(
        status="success",
        scan_id=scan.id,
        modality=prediction.modality,  # type: ignore[arg-type]
        accepted=True,
        eye_score=round(prediction.eye_score, 6),
        threshold=prediction.threshold,
        probabilities=ModalityProbabilities(**prediction.probabilities),
        quality_check="completed",
        quality_status=decision.quality_status,
        quality_label=quality_label,
        quality_accepted=True,
        quality_warning=decision.warning_message,
        quality_probabilities=quality_probs,
        quality_metrics=quality_metrics,
        quality_reasons=quality_reasons,
        screening_eligible=True,
        reject_reason=None,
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
