from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ModalityProbabilities(BaseModel):
    fundus: float
    front_eye: float
    face_or_selfie: float
    non_eye: float
    other_medical: float


class RoutingResultSchema(BaseModel):
    request_id: str
    modality: Literal["fundus", "front_eye", "reject"]
    selected_destination: Literal["model_a", "model_b", "none"]
    routing_status: Literal["routed", "rejected", "model_unavailable", "error"]
    model_configured: bool
    reason: str
    created_at: datetime | None = None


class ImageValidationResponse(BaseModel):
    status: Literal["success", "rejected"]
    scan_id: int | None = None
    modality: Literal["fundus", "front_eye", "reject"]
    accepted: bool
    eye_score: float = Field(ge=0.0, le=1.0)
    threshold: float
    probabilities: ModalityProbabilities
    quality_check: Literal["pending_separate_validator"] = "pending_separate_validator"
    screening_eligible: bool = False
    reject_reason: str | None = None
    routing: RoutingResultSchema | None = None
    message: str


class HealthResponse(BaseModel):
    status: str
    service: str
    database: str
    validator_loaded: bool
