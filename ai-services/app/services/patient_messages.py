from __future__ import annotations

from collections.abc import Iterable


def to_patient_quality_reasons(raw_reasons: Iterable[str]) -> list[str]:
    """Map technical IQA/suitability reasons into calm, plain patient-facing messages."""
    mapped: list[str] = []
    seen: set[str] = set()

    for raw in raw_reasons:
        low = raw.strip().lower()
        if not low:
            continue

        if "collage" in low or "multiple" in low:
            msg = "Please upload a single photograph of your eye, not a collage."
        elif "closed" in low:
            msg = "Please keep your eye open and look toward the camera."
        elif "couldn't see your eye" in low or "move your camera" in low or "not_visible" in low:
            msg = "We couldn't see your eye clearly. Please move your camera a little closer."
        elif "blur" in low or "insufficient detail" in low:
            msg = "Your image is a little blurry. Please hold your phone steady and try again."
        elif (
            "dark" in low
            or "bright" in low
            or "overexposed" in low
            or "illumination" in low
            or "shadow" in low
        ):
            msg = "Your image is too dark or bright. Please try again in better lighting."
        elif "contrast" in low:
            msg = "Your image lacks clear detail. Please try again in even lighting."
        elif "resolution" in low or "too low" in low:
            msg = "Your image is too small or unclear. Please move your camera a little closer and try again."
        elif "cannot be read" in low or "unsupported" in low:
            msg = "Please upload a clear photograph of your eye."
        elif "fundus image quality is insufficient" in low:
            msg = "Your retinal photo is not clear enough. Please retake the photo and try again."
        elif "minor limitations" in low:
            msg = "Your image can be used, though a clearer photo in even lighting may give better results."
        elif "no major global quality issue" in low:
            continue
        else:
            msg = "Please upload a clear photograph of your eye."

        if msg not in seen:
            seen.add(msg)
            mapped.append(msg)

    return mapped
