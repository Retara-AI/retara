from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import Settings
from app.core.exceptions import InvalidImageError, ModelUnavailableError, UnsupportedMediaError

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover - handled cleanly at runtime if onnxruntime not installed
    ort = None  # type: ignore[assignment]


_PIL_FORMAT_TO_MIME = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


@dataclass(frozen=True)
class ValidatorConfig:
    model_name: str
    version: str
    architecture: str
    input_size: tuple[int, int]
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    class_names: tuple[str, ...]
    rejection_threshold: float


@dataclass(frozen=True)
class DecodedImage:
    rgb_image: Image.Image
    width_px: int
    height_px: int
    mime_type: str


@dataclass(frozen=True)
class ModalityPrediction:
    modality: str  # "fundus" | "front_eye" | "reject"
    accepted: bool
    eye_score: float
    threshold: float
    probabilities: dict[str, float]
    reject_reason: str | None


def load_validator_config(config_path: Path) -> ValidatorConfig:
    data: dict[str, Any] = json.loads(config_path.read_text(encoding="utf-8"))
    size = data["input_size"]
    norm = data["normalization"]
    return ValidatorConfig(
        model_name=str(data["model_name"]),
        version=str(data["version"]),
        architecture=str(data["architecture"]),
        input_size=(int(size[0]), int(size[1])),
        mean=(float(norm["mean"][0]), float(norm["mean"][1]), float(norm["mean"][2])),
        std=(float(norm["std"][0]), float(norm["std"][1]), float(norm["std"][2])),
        class_names=tuple(str(c) for c in data["class_names"]),
        rejection_threshold=float(data["rejection_threshold"]),
    )


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_and_validate_image(
    raw_bytes: bytes,
    declared_mime_type: str | None,
    allowed_mime_types: tuple[str, ...],
) -> DecodedImage:
    if not raw_bytes:
        raise InvalidImageError("Uploaded file is empty.", code="empty_file")

    if declared_mime_type and declared_mime_type.lower() not in allowed_mime_types:
        raise UnsupportedMediaError(
            f"Unsupported media type '{declared_mime_type}'. Allowed types: JPEG, PNG, WEBP."
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            pil_format = (img.format or "").upper()
            actual_mime = _PIL_FORMAT_TO_MIME.get(pil_format)
            if actual_mime is None or actual_mime not in allowed_mime_types:
                raise UnsupportedMediaError(
                    "Unsupported image format. Only JPEG, PNG, and WEBP images are accepted."
                )
            # Force full decode to reject truncated/corrupted payloads
            img.load()
            transposed = ImageOps.exif_transpose(img)
            rgb = transposed.convert("RGB")
            width_px, height_px = rgb.size
    except UnsupportedMediaError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise InvalidImageError("Corrupted or unreadable image file.", code="corrupted_image") from exc

    if width_px <= 0 or height_px <= 0:
        raise InvalidImageError("Image has invalid dimensions.", code="invalid_dimensions")

    return DecodedImage(
        rgb_image=rgb,
        width_px=width_px,
        height_px=height_px,
        mime_type=actual_mime,
    )


def preprocess_image(rgb_image: Image.Image, config: ValidatorConfig) -> np.ndarray:
    resized = rgb_image.resize(config.input_size, Image.Resampling.BILINEAR)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    mean = np.array(config.mean, dtype=np.float32)
    std = np.array(config.std, dtype=np.float32)
    normalized = (arr - mean) / std
    # HWC -> NCHW
    chw = np.transpose(normalized, (2, 0, 1))
    return np.expand_dims(chw, axis=0).astype(np.float32)


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


class ONNXModalityValidator:
    """Startup-loaded ONNX Runtime EfficientNet-B0 modality classifier."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.config = load_validator_config(settings.validator_config_path)
        self.onnx_path = settings.validator_onnx_path
        self.weights_sha256 = (
            compute_file_sha256(self.onnx_path) if self.onnx_path.is_file() else ""
        )
        self.session: Any = None
        self.input_name: str | None = None

    def load(self) -> None:
        if ort is None:
            raise ModelUnavailableError("ONNX Runtime is not installed in this environment.")
        if not self.onnx_path.is_file():
            raise ModelUnavailableError("Modality validator ONNX artifact is missing.")
        self.session = ort.InferenceSession(
            str(self.onnx_path),
            providers=["CPUExecutionProvider"],
        )
        self.input_name = self.session.get_inputs()[0].name

    @property
    def is_loaded(self) -> bool:
        return self.session is not None and self.input_name is not None

    def predict(self, rgb_image: Image.Image) -> ModalityPrediction:
        if not self.is_loaded:
            raise ModelUnavailableError("Modality validator session is not initialized.")

        tensor = preprocess_image(rgb_image, self.config)
        outputs = self.session.run(None, {self.input_name: tensor})
        logits = np.asarray(outputs[0], dtype=np.float64).reshape(-1)
        if logits.shape[0] != len(self.config.class_names):
            raise ModelUnavailableError("Unexpected output shape from modality validator.")

        probs = _softmax(logits)
        prob_map = {
            name: float(prob)
            for name, prob in zip(self.config.class_names, probs, strict=True)
        }
        p_fundus = prob_map["fundus"]
        p_front = prob_map["front_eye"]
        eye_score = p_fundus + p_front

        if eye_score < self.config.rejection_threshold:
            return ModalityPrediction(
                modality="reject",
                accepted=False,
                eye_score=eye_score,
                threshold=self.config.rejection_threshold,
                probabilities=prob_map,
                reject_reason="not_eye",
            )

        selected = "fundus" if p_fundus >= p_front else "front_eye"
        return ModalityPrediction(
            modality=selected,
            accepted=True,
            eye_score=eye_score,
            threshold=self.config.rejection_threshold,
            probabilities=prob_map,
            reject_reason=None,
        )
