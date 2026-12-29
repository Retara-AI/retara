from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from app.core.exceptions import ModelUnavailableError

SuitabilityStatus = Literal["SUITABLE", "REJECT"]


@dataclass(frozen=True)
class FrontEyeSuitabilityResult:
    status: SuitabilityStatus
    suitable: bool
    reason_code: str | None
    patient_message: str | None
    diagnostic_reason: str
    eye_count: int
    open_eye_count: int
    collage_detected: bool
    authenticity_status: Literal["not_verified"] = "not_verified"


def _iou(box_a: tuple[int, int, int, int], box_b: tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    x1 = max(ax, bx)
    y1 = max(ay, by)
    x2 = min(ax + aw, bx + bw)
    y2 = min(ay + ah, by + bh)
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = (x2 - x1) * (y2 - y1)
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


def _merge_boxes(boxes: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    if not boxes:
        return []
    # Sort largest area first
    sorted_boxes = sorted(boxes, key=lambda b: b[2] * b[3], reverse=True)
    kept: list[tuple[int, int, int, int]] = []
    for box in sorted_boxes:
        bx, by, bw, bh = box
        bcx, bcy = bx + bw / 2.0, by + bh / 2.0
        merged = False
        for k in kept:
            kx, ky, kw, kh = k
            kcx, kcy = kx + kw / 2.0, ky + kh / 2.0
            dist = ((bcx - kcx) ** 2 + (bcy - kcy) ** 2) ** 0.5
            if _iou(box, k) > 0.3 or dist < 0.55 * max(bw, kw, bh, kh):
                merged = True
                break
        if not merged:
            kept.append(box)
    return kept


def _detect_collage_seams(gray: np.ndarray) -> bool:
    """Detect uniform border/seam lines splitting two textured panels into a collage."""
    h, w = gray.shape
    if h < 120 or w < 120:
        return False

    row_stds = np.std(gray, axis=1)
    row_means = np.mean(gray, axis=1)
    h_seams = 0
    in_seam = False
    for y in range(int(h * 0.12), int(h * 0.88)):
        y_prev = max(0, y - 6)
        y_next = min(h - 1, y + 6)
        # A collage divider is a flat strip between two textured/active panels
        is_flat_divider = (
            row_stds[y] < 6.0
            and row_stds[y_prev] > 8.0
            and row_stds[y_next] > 8.0
            and (
                abs(float(row_means[y]) - float(row_means[y_prev])) > 12.0
                or abs(float(row_means[y]) - float(row_means[y_next])) > 12.0
            )
        )
        if is_flat_divider and not in_seam:
            h_seams += 1
            in_seam = True
        elif not is_flat_divider:
            in_seam = False

    col_stds = np.std(gray, axis=0)
    col_means = np.mean(gray, axis=0)
    v_seams = 0
    in_seam = False
    for x in range(int(w * 0.12), int(w * 0.88)):
        x_prev = max(0, x - 6)
        x_next = min(w - 1, x + 6)
        is_flat_divider = (
            col_stds[x] < 6.0
            and col_stds[x_prev] > 8.0
            and col_stds[x_next] > 8.0
            and (
                abs(float(col_means[x]) - float(col_means[x_prev])) > 12.0
                or abs(float(col_means[x]) - float(col_means[x_next])) > 12.0
            )
        )
        if is_flat_divider and not in_seam:
            v_seams += 1
            in_seam = True
        elif not is_flat_divider:
            in_seam = False

    return (h_seams + v_seams) >= 2


def _is_eye_roi_open(gray: np.ndarray, box: tuple[int, int, int, int]) -> bool:
    """
    Evaluate whether an eye ROI shows an open eye (iris/pupil opening + flank contrast)
    rather than a closed eyelid or uniform skin.
    """
    x, y, w, h = box
    roi = gray[max(0, y) : y + h, max(0, x) : x + w]
    if roi.size == 0 or roi.shape[0] < 16 or roi.shape[1] < 16:
        return False

    rh, rw = roi.shape
    # Focus on central band where iris/pupil sits in an open eye
    cy1, cy2 = int(rh * 0.2), int(rh * 0.8)
    cx1, cx2 = int(rw * 0.2), int(rw * 0.8)
    center = roi[cy1:cy2, cx1:cx2]
    if center.size == 0:
        return False

    # Adaptive dark threshold relative to ROI brightness
    roi_p80 = float(np.percentile(roi, 80))
    center_p15 = float(np.percentile(center, 15))
    contrast_gap = roi_p80 - center_p15
    if contrast_gap < 22.0:
        return False

    # Check vertical thickness of the dark iris/pupil opening in the middle columns
    dark_thresh = center_p15 + 0.35 * contrast_gap
    mid_band = roi[:, int(rw * 0.3) : int(rw * 0.7)]
    if mid_band.size == 0:
        return False
    dark_mask = mid_band < dark_thresh
    row_dark_frac = np.mean(dark_mask, axis=1)
    active_rows = int(np.sum(row_dark_frac > 0.20))
    vertical_span_ratio = active_rows / max(1, rh)

    # Closed eyelids have a thin lash line (vertical_span_ratio < 0.16) or no dark iris core
    return vertical_span_ratio >= 0.18


def _detect_closeup_eye(gray: np.ndarray) -> tuple[bool, bool]:
    """
    Fallback for tight close-up smartphone eye photos where Haar cascades miss
    because the eye fills most of the frame.
    Returns (eye_present, eye_open).
    """
    h, w = gray.shape
    cy1, cy2 = int(h * 0.15), int(h * 0.85)
    cx1, cx2 = int(w * 0.15), int(w * 0.85)
    center = gray[cy1:cy2, cx1:cx2]
    if center.size == 0:
        return False, False

    p95 = float(np.percentile(center, 95))
    p02 = float(np.percentile(center, 2))
    if (p95 - p02) < 35.0:
        return False, False

    # Look for a dark circular/elliptical iris/pupil contour in the central region
    blurred = cv2.GaussianBlur(center, (7, 7), 0)
    thresh_val = p02 + 0.30 * (p95 - p02)
    dark_bin = (blurred < thresh_val).astype(np.uint8) * 255
    contours, _ = cv2.findContours(dark_bin, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    center_area = float(center.shape[0] * center.shape[1])
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < center_area * 0.008 or area > center_area * 0.65:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bh < 18 or bw < 18:
            continue
        aspect = bw / float(bh)
        # An open iris/pupil is roughly circular/slightly elliptical (0.55..1.85),
        # whereas a closed eyelid crease is a wide thin horizontal strip (aspect > 2.4).
        if 0.55 <= aspect <= 1.85:
            return True, True
        if aspect > 2.4 and bh < center.shape[0] * 0.16:
            return True, False

    return False, False


class FrontEyeSuitabilityValidator:
    """
    Local OpenCV Haar-cascade + anatomical eye-openness + collage suitability validator.

    Limitations:
    - Does not verify whether an image is AI-generated (`authenticity_status="not_verified"`).
    - Designed as a pre-screening suitability gate before OpenCV front-eye IQA.
    """

    def __init__(self) -> None:
        self._face_cascade: cv2.CascadeClassifier | None = None
        self._eye_cascade: cv2.CascadeClassifier | None = None
        self._eye_glasses_cascade: cv2.CascadeClassifier | None = None

    def load(self) -> None:
        haar_dir = Path(cv2.data.haarcascades)
        face_xml = haar_dir / "haarcascade_frontalface_default.xml"
        eye_xml = haar_dir / "haarcascade_eye.xml"
        glasses_xml = haar_dir / "haarcascade_eye_tree_eyeglasses.xml"

        for p in (face_xml, eye_xml, glasses_xml):
            if not p.is_file():
                raise ModelUnavailableError(
                    "Front-eye suitability cascade resource is missing."
                )

        face_c = cv2.CascadeClassifier(str(face_xml))
        eye_c = cv2.CascadeClassifier(str(eye_xml))
        glasses_c = cv2.CascadeClassifier(str(glasses_xml))

        if face_c.empty() or eye_c.empty() or glasses_c.empty():
            raise ModelUnavailableError(
                "Front-eye suitability cascades failed to initialize."
            )

        self._face_cascade = face_c
        self._eye_cascade = eye_c
        self._eye_glasses_cascade = glasses_c

    @property
    def is_ready(self) -> bool:
        return (
            self._face_cascade is not None
            and self._eye_cascade is not None
            and self._eye_glasses_cascade is not None
        )

    def assess_path(self, image_path: Path) -> FrontEyeSuitabilityResult:
        if not self.is_ready:
            raise ModelUnavailableError(
                "Front-eye suitability validator is currently unavailable."
            )

        image = cv2.imread(str(image_path))
        if image is None:
            return FrontEyeSuitabilityResult(
                status="REJECT",
                suitable=False,
                reason_code="unsupported_image",
                patient_message="Please upload a clear photograph of your eye.",
                diagnostic_reason="Image could not be decoded by OpenCV.",
                eye_count=0,
                open_eye_count=0,
                collage_detected=False,
            )

        orig_h, orig_w = image.shape[:2]
        scale = min(640.0 / max(1, orig_w), 640.0 / max(1, orig_h), 1.0)
        proc_w = max(1, int(orig_w * scale))
        proc_h = max(1, int(orig_h * scale))
        resized = cv2.resize(image, (proc_w, proc_h)) if scale < 1.0 else image
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

        # Check C (early): Collage seam / grid detection
        if _detect_collage_seams(gray):
            return FrontEyeSuitabilityResult(
                status="REJECT",
                suitable=False,
                reason_code="collage_detected",
                patient_message="Please upload a single photograph of your eye, not a collage.",
                diagnostic_reason="Grid/seam dividers detected indicating a multi-panel collage.",
                eye_count=0,
                open_eye_count=0,
                collage_detected=True,
            )

        assert self._face_cascade is not None
        assert self._eye_cascade is not None
        assert self._eye_glasses_cascade is not None

        min_eye = max(20, int(min(proc_w, proc_h) * 0.07))
        detected_boxes: list[tuple[int, int, int, int]] = []

        faces = self._face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=4, minSize=(60, 60)
        )
        if len(faces) > 0:
            for fx, fy, fw, fh in faces:
                upper_h = int(fh * 0.6)
                face_roi = gray[fy : fy + upper_h, fx : fx + fw]
                for cascade in (self._eye_cascade, self._eye_glasses_cascade):
                    eyes = cascade.detectMultiScale(
                        face_roi, scaleFactor=1.1, minNeighbors=4, minSize=(min_eye, min_eye)
                    )
                    for ex, ey, ew, eh in eyes:
                        detected_boxes.append((int(fx + ex), int(fy + ey), int(ew), int(eh)))
        else:
            # No full face required (close-up smartphone eye photo)
            for cascade in (self._eye_cascade, self._eye_glasses_cascade):
                eyes = cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(min_eye, min_eye)
                )
                for ex, ey, ew, eh in eyes:
                    detected_boxes.append((int(ex), int(ey), int(ew), int(eh)))

        merged_boxes = _merge_boxes(detected_boxes)

        # Check C: Multiple unrelated eye regions (> 2 eyes = collage)
        if len(merged_boxes) >= 3:
            return FrontEyeSuitabilityResult(
                status="REJECT",
                suitable=False,
                reason_code="collage_detected",
                patient_message="Please upload a single photograph of your eye, not a collage.",
                diagnostic_reason=f"Detected {len(merged_boxes)} separate eye-like regions.",
                eye_count=len(merged_boxes),
                open_eye_count=0,
                collage_detected=True,
            )

        # If 2 eyes detected, check if they look like a natural pair vs stacked collage
        if len(merged_boxes) == 2:
            (x1, y1, w1, h1), (x2, y2, w2, h2) = merged_boxes
            y_diff = abs((y1 + h1 / 2.0) - (y2 + h2 / 2.0))
            if y_diff > 0.35 * proc_h:
                return FrontEyeSuitabilityResult(
                    status="REJECT",
                    suitable=False,
                    reason_code="collage_detected",
                    patient_message="Please upload a single photograph of your eye, not a collage.",
                    diagnostic_reason="Two vertically stacked eye regions suggest a collage.",
                    eye_count=2,
                    open_eye_count=0,
                    collage_detected=True,
                )

        # Check A & B: Eye presence and openness
        if len(merged_boxes) == 0:
            eye_present, eye_open = _detect_closeup_eye(gray)
            if not eye_present:
                return FrontEyeSuitabilityResult(
                    status="REJECT",
                    suitable=False,
                    reason_code="eye_not_visible",
                    patient_message="We couldn't see your eye clearly. Please move your camera a little closer.",
                    diagnostic_reason="No visible eye region or iris/pupil opening detected.",
                    eye_count=0,
                    open_eye_count=0,
                    collage_detected=False,
                )
            if not eye_open:
                return FrontEyeSuitabilityResult(
                    status="REJECT",
                    suitable=False,
                    reason_code="eye_closed",
                    patient_message="Please keep your eye open and look toward the camera.",
                    diagnostic_reason="Close-up eye appears closed or substantially obscured.",
                    eye_count=1,
                    open_eye_count=0,
                    collage_detected=False,
                )
            return FrontEyeSuitabilityResult(
                status="SUITABLE",
                suitable=True,
                reason_code=None,
                patient_message=None,
                diagnostic_reason="Close-up open eye region detected.",
                eye_count=1,
                open_eye_count=1,
                collage_detected=False,
            )

        # Check minimum size of detected Haar eye regions
        max_eye_w = max(b[2] for b in merged_boxes)
        if max_eye_w < proc_w * 0.08:
            return FrontEyeSuitabilityResult(
                status="REJECT",
                suitable=False,
                reason_code="eye_too_small",
                patient_message="We couldn't see your eye clearly. Please move your camera a little closer.",
                diagnostic_reason=f"Eye region too small ({max_eye_w}px in {proc_w}px frame).",
                eye_count=len(merged_boxes),
                open_eye_count=0,
                collage_detected=False,
            )

        open_count = sum(1 for b in merged_boxes if _is_eye_roi_open(gray, b))
        if open_count == 0:
            return FrontEyeSuitabilityResult(
                status="REJECT",
                suitable=False,
                reason_code="eye_closed",
                patient_message="Please keep your eye open and look toward the camera.",
                diagnostic_reason="Detected eye region(s) appear closed or lack visible iris/pupil opening.",
                eye_count=len(merged_boxes),
                open_eye_count=0,
                collage_detected=False,
            )

        return FrontEyeSuitabilityResult(
            status="SUITABLE",
            suitable=True,
            reason_code=None,
            patient_message=None,
            diagnostic_reason=f"Detected {len(merged_boxes)} eye(s), {open_count} open.",
            eye_count=len(merged_boxes),
            open_eye_count=open_count,
            collage_detected=False,
        )
