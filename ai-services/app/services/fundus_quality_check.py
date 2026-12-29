from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.core.config import Settings
from app.core.exceptions import ModelUnavailableError
from app.services.quality_policy import QualityStatus

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover
    ort = None  # type: ignore[assignment]


@dataclass(frozen=True)
class FundusIQAConfig:
    input_size: tuple[int, int]
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    class_mapping: dict[int, str]


@dataclass(frozen=True)
class FundusQualityResult:
    status: QualityStatus  # "GOOD" | "USABLE" | "REJECT"
    label: str  # "Good" | "Usable" | "Reject"
    probabilities: dict[str, float]
    reasons: list[str]
    score: float


def load_fundus_iqa_config(path: Path) -> FundusIQAConfig:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    shape = data["input_shape"]
    norm = data["normalization"]
    mapping = {int(k): str(v) for k, v in data["class_mapping"].items()}
    return FundusIQAConfig(
        input_size=(int(shape[2]), int(shape[3])),
        mean=(float(norm["mean"][0]), float(norm["mean"][1]), float(norm["mean"][2])),
        std=(float(norm["std"][0]), float(norm["std"][1]), float(norm["std"][2])),
        class_mapping=mapping,
    )


def square_pad_rgb(rgb_image: Image.Image) -> Image.Image:
    """Pad shorter dimension with black pixels to preserve aspect ratio."""
    rgb = rgb_image.convert("RGB") if rgb_image.mode != "RGB" else rgb_image
    width, height = rgb.size
    if width == height:
        return rgb
    side = max(width, height)
    canvas = Image.new("RGB", (side, side), (0, 0, 0))
    offset = ((side - width) // 2, (side - height) // 2)
    canvas.paste(rgb, offset)
    return canvas


def preprocess_fundus_iqa(rgb_image: Image.Image, config: FundusIQAConfig) -> np.ndarray:
    """SquarePad (black) -> Bicubic 224x224 -> float32 [0,1] -> ImageNet norm -> NCHW."""
    squared = square_pad_rgb(rgb_image)
    resized = squared.resize(config.input_size, Image.Resampling.BICUBIC)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    mean = np.array(config.mean, dtype=np.float32)
    std = np.array(config.std, dtype=np.float32)
    normalized = (arr - mean) / std
    chw = np.transpose(normalized, (2, 0, 1))
    return np.expand_dims(chw, axis=0).astype(np.float32)


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


class FundusQualityValidator:
    """Startup-loaded ONNX Runtime EfficientNet-B0 fundus IQA classifier."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.config = load_fundus_iqa_config(settings.fundus_iqa_preprocessing_path)
        self.onnx_path = settings.fundus_iqa_onnx_path
        self.session: Any = None
        self.input_name: str | None = None

    def load(self) -> None:
        if ort is None:
            raise ModelUnavailableError("ONNX Runtime is not installed in this environment.")
        if not self.onnx_path.is_file():
            raise ModelUnavailableError("Fundus IQA ONNX model artifact is missing.")
        session = ort.InferenceSession(
            str(self.onnx_path),
            providers=["CPUExecutionProvider"],
        )
        inputs = session.get_inputs()
        outputs = session.get_outputs()
        if not inputs or len(inputs[0].shape) != 4 or inputs[0].shape[1:] != [3, 224, 224]:
            raise ModelUnavailableError("Unexpected input interface on Fundus IQA ONNX model.")
        if not outputs or len(outputs[0].shape) != 2 or outputs[0].shape[1] != 3:
            raise ModelUnavailableError("Unexpected output interface on Fundus IQA ONNX model.")
        self.session = session
        self.input_name = inputs[0].name

    @property
    def is_loaded(self) -> bool:
        return self.session is not None and self.input_name is not None

    def assess(self, rgb_image: Image.Image) -> FundusQualityResult:
        if not self.is_loaded:
            raise ModelUnavailableError(
                "Fundus image quality model is currently unavailable."
            )

        tensor = preprocess_fundus_iqa(rgb_image, self.config)
        outputs = self.session.run(None, {self.input_name: tensor})
        logits = np.asarray(outputs[0], dtype=np.float64).reshape(-1)
        if logits.shape[0] != len(self.config.class_mapping):
            raise ModelUnavailableError("Unexpected output shape from Fundus IQA model.")

        probs = _softmax(logits)
        prob_map = {
            self.config.class_mapping[idx]: float(probs[idx])
            for idx in range(len(self.config.class_mapping))
        }
        pred_idx = int(np.argmax(probs))
        label = self.config.class_mapping[pred_idx]
        status: QualityStatus = label.upper()  # type: ignore[assignment]

        if status == "REJECT":
            reasons = [
                "Fundus image quality is insufficient for reliable screening. Please retake the image."
            ]
        elif status == "USABLE":
            reasons = [
                "Fundus image quality is usable with minor limitations."
            ]
        else:
            reasons = []

        return FundusQualityResult(
            status=status,
            label=label,
            probabilities=prob_map,
            reasons=reasons,
            score=float(prob_map[label]),
        )
