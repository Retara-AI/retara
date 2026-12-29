from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.images import ImageValidationResponse
from app.services.front_eye_quality_check import FrontEyeQualityAdapter
from app.services.front_eye_suitability import FrontEyeSuitabilityValidator
from app.services.fundus_quality_check import FundusQualityValidator
from app.services.modality_validator import ONNXModalityValidator
from app.services.routing import ModalityRoutingService
from app.services.scan_pipeline import process_image_validation
from app.services.storage import get_image_storage

router = APIRouter(prefix="/api/v1/images", tags=["Images"])


def get_validator(request: Request) -> ONNXModalityValidator:
    return request.app.state.modality_validator


def get_fundus_iqa(request: Request) -> FundusQualityValidator:
    return request.app.state.fundus_iqa


def get_front_eye_iqa(request: Request) -> FrontEyeQualityAdapter:
    return request.app.state.front_eye_iqa


def get_front_eye_suitability(request: Request) -> FrontEyeSuitabilityValidator:
    return request.app.state.front_eye_suitability


def get_routing_service(request: Request) -> ModalityRoutingService:
    return request.app.state.routing_service


@router.post("/validate", response_model=ImageValidationResponse)
async def validate_image(
    file: UploadFile = File(...),
    user_id: int | None = Form(default=None),
    consent_record_id: int | None = Form(default=None),
    eye_side: Literal["left", "right", "unknown"] = Form(default="unknown"),
    source: Literal["upload", "camera"] = Form(default="upload"),
    device_model: str | None = Form(default=None, max_length=80),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    validator: ONNXModalityValidator = Depends(get_validator),
    fundus_iqa: FundusQualityValidator = Depends(get_fundus_iqa),
    front_eye_iqa: FrontEyeQualityAdapter = Depends(get_front_eye_iqa),
    front_eye_suitability: FrontEyeSuitabilityValidator = Depends(get_front_eye_suitability),
    routing_service: ModalityRoutingService = Depends(get_routing_service),
) -> ImageValidationResponse:
    raw_bytes = await file.read()
    storage = get_image_storage(settings)
    return process_image_validation(
        db=db,
        settings=settings,
        validator=validator,
        fundus_iqa=fundus_iqa,
        front_eye_iqa=front_eye_iqa,
        front_eye_suitability=front_eye_suitability,
        routing_service=routing_service,
        storage=storage,
        raw_bytes=raw_bytes,
        declared_mime_type=file.content_type,
        original_filename=file.filename,
        user_id=user_id,
        consent_record_id=consent_record_id,
        eye_side=eye_side,
        source=source,
        device_model=device_model,
    )
