from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

QualityStatus = Literal["GOOD", "USABLE", "REJECT"]


@dataclass(frozen=True)
class QualityDecision:
    quality_status: QualityStatus
    action: Literal["accept", "accept_with_warning", "reject"]
    quality_accepted: bool
    screening_eligible: bool
    warning_message: str | None


QUALITY_POLICY_MAP: dict[str, QualityDecision] = {
    "GOOD": QualityDecision(
        quality_status="GOOD",
        action="accept",
        quality_accepted=True,
        screening_eligible=True,
        warning_message=None,
    ),
    "USABLE": QualityDecision(
        quality_status="USABLE",
        action="accept_with_warning",
        quality_accepted=True,
        screening_eligible=True,
        warning_message=(
            "Your image can be used, though a clearer photo in even lighting may give better results."
        ),
    ),
    "REJECT": QualityDecision(
        quality_status="REJECT",
        action="reject",
        quality_accepted=False,
        screening_eligible=False,
        warning_message=None,
    ),
}


def evaluate_quality_decision(raw_status: str) -> QualityDecision:
    normalized = raw_status.strip().upper()
    if normalized not in QUALITY_POLICY_MAP:
        raise ValueError(f"Unsupported quality status: {raw_status}")
    return QUALITY_POLICY_MAP[normalized]
