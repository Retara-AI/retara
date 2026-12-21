from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.models.ai_models import RoutingLog


class DiseaseModelAdapter(Protocol):
    name: str
    destination_key: str
    is_configured: bool

    def analyze(self, scan_id: int | None, storage_key: str) -> dict:
        ...


class UnconfiguredDiseaseModelAdapter:
    """Placeholder adapter for pending disease-analysis models (Model A / Model B)."""

    def __init__(self, name: str, destination_key: str) -> None:
        self.name = name
        self.destination_key = destination_key
        self.is_configured = False

    def analyze(self, scan_id: int | None, storage_key: str) -> dict:
        raise RuntimeError(f"{self.name} is not configured yet.")


@dataclass(frozen=True)
class RoutingDecision:
    request_id: str
    modality: str
    selected_destination: str
    routing_status: str
    model_configured: bool
    reason: str
    created_at: datetime | None


class ModalityRoutingService:
    """SCR-04: Routes accepted eye modalities to Model A (fundus) or Model B (front_eye)."""

    def __init__(
        self,
        model_a: DiseaseModelAdapter | None = None,
        model_b: DiseaseModelAdapter | None = None,
    ) -> None:
        self.model_a: DiseaseModelAdapter = model_a or UnconfiguredDiseaseModelAdapter(
            name="Model A (Fundus Disease Screening)",
            destination_key="model_a",
        )
        self.model_b: DiseaseModelAdapter = model_b or UnconfiguredDiseaseModelAdapter(
            name="Model B (Front-Eye Disease Screening)",
            destination_key="model_b",
        )

    def route_and_log(
        self,
        db: Session,
        *,
        modality: str,
        scan_id: int | None,
        storage_key: str | None = None,
        request_id: str | None = None,
    ) -> RoutingDecision:
        req_id = request_id or uuid.uuid4().hex

        if modality == "fundus":
            adapter = self.model_a
        elif modality == "front_eye":
            adapter = self.model_b
        else:
            log = RoutingLog(
                request_id=req_id,
                scan_id=scan_id,
                modality=modality,
                selected_destination="none",
                routing_status="rejected",
                reason="Rejected images are blocked from reaching disease models.",
            )
            db.add(log)
            db.flush()
            return RoutingDecision(
                request_id=req_id,
                modality=modality,
                selected_destination="none",
                routing_status="rejected",
                model_configured=False,
                reason=log.reason or "Rejected.",
                created_at=log.created_at,
            )

        if not adapter.is_configured:
            log = RoutingLog(
                request_id=req_id,
                scan_id=scan_id,
                modality=modality,
                selected_destination=adapter.destination_key,
                routing_status="model_unavailable",
                reason=f"{adapter.name} is not configured yet.",
            )
            db.add(log)
            db.flush()
            return RoutingDecision(
                request_id=req_id,
                modality=modality,
                selected_destination=adapter.destination_key,
                routing_status="model_unavailable",
                model_configured=False,
                reason=log.reason or "Model unavailable.",
                created_at=log.created_at,
            )

        try:
            adapter.analyze(scan_id=scan_id, storage_key=storage_key or "")
            status_val = "routed"
            reason_val = f"Routed {modality} scan to {adapter.name}."
        except Exception:
            status_val = "error"
            reason_val = f"Execution failed while routing {modality} scan to {adapter.name}."

        log = RoutingLog(
            request_id=req_id,
            scan_id=scan_id,
            modality=modality,
            selected_destination=adapter.destination_key,
            routing_status=status_val,
            reason=reason_val,
        )
        db.add(log)
        db.flush()
        return RoutingDecision(
            request_id=req_id,
            modality=modality,
            selected_destination=adapter.destination_key,
            routing_status=status_val,
            model_configured=True,
            reason=reason_val,
            created_at=log.created_at,
        )
