from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.exceptions import ModelUnavailableError
from app.services.quality_policy import QualityStatus

try:
    from app.models.fronteye_quality_check.retara_front_eye_iqa import (
        assess_front_eye_quality,
    )
except Exception:  # pragma: no cover
    assess_front_eye_quality = None  # type: ignore[assignment]


@dataclass(frozen=True)
class FrontEyeQualityResult:
    status: QualityStatus  # "GOOD" | "USABLE" | "REJECT"
    label: str  # "Good" | "Usable" | "Reject"
    reasons: list[str]
    metrics: dict[str, str | float]


def _normalize_reasons(raw_reasons: Any) -> list[str]:
    if raw_reasons is None:
        return []
    if isinstance(raw_reasons, list):
        return [str(item).strip() for item in raw_reasons if str(item).strip()]
    if isinstance(raw_reasons, str):
        return [part.strip() for part in raw_reasons.split(";") if part.strip()]
    text = str(raw_reasons).strip()
    return [text] if text else []


def _extract_metrics(raw_output: dict[str, Any]) -> dict[str, str | float]:
    metric_keys = (
        "Resolution",
        "Brightness",
        "Contrast",
        "Dynamic range",
        "Laplacian median",
        "Laplacian P25",
        "Tenengrad median",
        "Dark pixels %",
        "Bright pixels %",
        "Illumination variation",
    )
    metrics: dict[str, str | float] = {}
    for key in metric_keys:
        if key in raw_output and raw_output[key] is not None:
            metrics[key] = raw_output[key]
    return metrics


class FrontEyeQualityAdapter:
    """Thin adapter around the existing OpenCV front-eye IQA module."""

    @property
    def is_ready(self) -> bool:
        return assess_front_eye_quality is not None

    def assess_path(self, image_path: Path) -> FrontEyeQualityResult:
        if assess_front_eye_quality is None:
            raise ModelUnavailableError(
                "Front-eye image quality module is currently unavailable."
            )

        raw = assess_front_eye_quality(str(image_path))
        if not isinstance(raw, dict) or "Result" not in raw:
            raise ModelUnavailableError("Unexpected output from front-eye quality module.")

        raw_result = str(raw["Result"]).strip().upper()
        if raw_result not in {"GOOD", "USABLE", "REJECT"}:
            raise ModelUnavailableError("Unsupported result label from front-eye quality module.")

        status: QualityStatus = raw_result  # type: ignore[assignment]
        label = status.capitalize()
        reasons = _normalize_reasons(raw.get("Reasons"))
        metrics = _extract_metrics(raw)

        return FrontEyeQualityResult(
            status=status,
            label=label,
            reasons=reasons,
            metrics=metrics,
        )

    def assess_bytes(self, raw_bytes: bytes, suffix: str = ".png") -> FrontEyeQualityResult:
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(raw_bytes)
                tmp_path = Path(tmp.name)
            return self.assess_path(tmp_path)
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
