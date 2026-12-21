from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.main import create_app
from app.models.ai_models import EyeScan, RoutingLog
from app.services.modality_validator import (
    ONNXModalityValidator,
    decode_and_validate_image,
    load_validator_config,
    preprocess_image,
)
from app.services.routing import ModalityRoutingService


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (256, 256)) -> bytes:
    img = Image.new("RGB", size, color=(120, 60, 40))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class FakeONNXSession:
    """Deterministic ONNX session stub returning fixed raw logits for unit tests."""

    def __init__(self, logits: list[float]) -> None:
        self._logits = np.array([logits], dtype=np.float32)

    def get_inputs(self):
        inp = MagicMock()
        inp.name = "input"
        return [inp]

    def run(self, _output_names, _inputs):
        return [self._logits]


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("UPLOAD_STORAGE_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as tc:
        yield tc
    get_settings.cache_clear()


def test_health_endpoint_and_db_connection(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["service"] == "retara-ai-services"
    assert body["database"] == "ok"
    assert body["status"] == "ok"

    with SessionLocal() as db:
        val = db.execute(text("SELECT 1")).scalar_one()
        assert val == 1


def test_corrupted_image_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("broken.jpg", b"not-a-real-jpeg-payload", "image/jpeg")},
    )
    assert res.status_code == 400
    body = res.json()
    assert body["status"] == "error"
    assert body["code"] == "corrupted_image"


def test_unsupported_image_type_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert res.status_code == 415
    body = res.json()
    assert body["status"] == "error"
    assert body["code"] == "unsupported_media_type"


def test_file_size_limit_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 10)
    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("scan.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 413
    assert res.json()["code"] == "file_too_large"


def test_exif_orientation_and_rgb_preprocessing() -> None:
    settings = get_settings()
    cfg = load_validator_config(settings.validator_config_path)
    # Create image with EXIF Orientation=6 (90 deg CW -> 100x200 becomes 200x100)
    img = Image.new("RGBA", (100, 200), color=(255, 0, 0, 255))
    exif = Image.Exif()
    exif[274] = 6
    buf = io.BytesIO()
    img.save(buf, format="PNG", exif=exif)

    decoded = decode_and_validate_image(buf.getvalue(), "image/png", settings.ALLOWED_IMAGE_MIME_TYPES)
    assert decoded.rgb_image.mode == "RGB"
    assert (decoded.width_px, decoded.height_px) == (200, 100)

    tensor = preprocess_image(decoded.rgb_image, cfg)
    assert tensor.shape == (1, 3, 224, 224)
    assert tensor.dtype == np.float32


def test_fundus_classification_and_route_to_model_a(client: TestClient) -> None:
    # Class order: ["face_or_selfie", "front_eye", "fundus", "non_eye", "other_medical"]
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, -5.0, 10.0, -10.0, -10.0])
    validator.input_name = "input"

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("fundus.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["modality"] == "fundus"
    assert body["accepted"] is True
    assert body["eye_score"] >= 0.9892419
    assert body["quality_check"] == "pending_separate_validator"
    assert body["screening_eligible"] is False
    assert body["routing"]["selected_destination"] == "model_a"
    assert body["routing"]["routing_status"] == "model_unavailable"
    assert body["routing"]["model_configured"] is False

    with SessionLocal() as db:
        scan = db.scalar(select(EyeScan).where(EyeScan.id == body["scan_id"]))
        assert scan is not None
        assert scan.validation_status == "accepted"
        assert scan.image_type == "fundus"
        assert scan.quality_score is None

        log = db.scalar(select(RoutingLog).where(RoutingLog.scan_id == scan.id))
        assert log is not None
        assert log.selected_destination == "model_a"
        assert log.modality == "fundus"


def test_front_eye_classification_and_route_to_model_b(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, 10.0, -5.0, -10.0, -10.0])
    validator.input_name = "input"

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("front.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["modality"] == "front_eye"
    assert body["accepted"] is True
    assert body["routing"]["selected_destination"] == "model_b"
    assert body["routing"]["routing_status"] == "model_unavailable"


def test_non_eye_and_threshold_rejection_never_reach_disease_models(client: TestClient) -> None:
    model_a = MagicMock()
    model_a.name = "Model A"
    model_a.destination_key = "model_a"
    model_a.is_configured = True

    model_b = MagicMock()
    model_b.name = "Model B"
    model_b.destination_key = "model_b"
    model_b.is_configured = True

    client.app.state.routing_service = ModalityRoutingService(model_a=model_a, model_b=model_b)
    validator: ONNXModalityValidator = client.app.state.modality_validator

    # Case 1: clearly non_eye
    validator.session = FakeONNXSession([-5.0, -5.0, -5.0, 10.0, -5.0])
    validator.input_name = "input"
    res1 = client.post(
        "/api/v1/images/validate",
        files={"file": ("table.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res1.status_code == 200
    b1 = res1.json()
    assert b1["status"] == "rejected"
    assert b1["modality"] == "reject"
    assert b1["accepted"] is False
    assert b1["reject_reason"] == "not_eye"
    assert b1["routing"]["selected_destination"] == "none"
    assert b1["routing"]["routing_status"] == "rejected"

    # Case 2: eye_score just below threshold 0.9892419 (e.g. ~0.95)
    # P(fundus)=0.95, P(non_eye)=0.05 -> ln(0.95/0.05) ~= 2.9444
    validator.session = FakeONNXSession([-20.0, -20.0, 2.9444, 0.0, -20.0])
    res2 = client.post(
        "/api/v1/images/validate",
        files={"file": ("borderline.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res2.status_code == 200
    b2 = res2.json()
    assert b2["accepted"] is False
    assert b2["modality"] == "reject"
    assert 0.90 < b2["eye_score"] < 0.9892419

    model_a.analyze.assert_not_called()
    model_b.analyze.assert_not_called()


def test_configured_disease_model_adapters_route_correctly(client: TestClient) -> None:
    model_a = MagicMock()
    model_a.name = "Model A"
    model_a.destination_key = "model_a"
    model_a.is_configured = True
    model_a.analyze.return_value = {"ok": True}

    model_b = MagicMock()
    model_b.name = "Model B"
    model_b.destination_key = "model_b"
    model_b.is_configured = True
    model_b.analyze.return_value = {"ok": True}

    client.app.state.routing_service = ModalityRoutingService(model_a=model_a, model_b=model_b)
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.input_name = "input"

    validator.session = FakeONNXSession([-10.0, -5.0, 10.0, -10.0, -10.0])
    r_a = client.post(
        "/api/v1/images/validate",
        files={"file": ("fundus.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert r_a.status_code == 200
    assert r_a.json()["routing"]["routing_status"] == "routed"
    model_a.analyze.assert_called_once()
    model_b.analyze.assert_not_called()

    model_a.reset_mock()
    validator.session = FakeONNXSession([-10.0, 10.0, -5.0, -10.0, -10.0])
    r_b = client.post(
        "/api/v1/images/validate",
        files={"file": ("front.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert r_b.status_code == 200
    assert r_b.json()["routing"]["routing_status"] == "routed"
    model_b.analyze.assert_called_once()
    model_a.analyze.assert_not_called()


def test_real_onnx_session_if_available() -> None:
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        pytest.skip("onnxruntime not installed yet in .venv")

    settings = get_settings()
    validator = ONNXModalityValidator(settings)
    validator.load()
    assert validator.is_loaded is True
    img = Image.new("RGB", (224, 224), color=(10, 10, 10))
    pred = validator.predict(img)
    assert pred.modality in {"fundus", "front_eye", "reject"}
    assert 0.0 <= pred.eye_score <= 1.0
