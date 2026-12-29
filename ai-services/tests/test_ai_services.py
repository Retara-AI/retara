from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import ModelUnavailableError
from app.main import create_app
from app.models.ai_models import EyeScan, RoutingLog
from app.services.front_eye_quality_check import (
    FrontEyeQualityAdapter,
    FrontEyeQualityResult,
)
from app.services.front_eye_suitability import FrontEyeSuitabilityValidator
from app.services.fundus_quality_check import (
    FundusQualityValidator,
    load_fundus_iqa_config,
    preprocess_fundus_iqa,
    square_pad_rgb,
)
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
    """Deterministic ONNX session stub returning fixed raw logits."""

    def __init__(self, logits: list[float]) -> None:
        self._logits = np.array([logits], dtype=np.float32)

    def get_inputs(self):
        inp = MagicMock()
        inp.name = "image"
        inp.shape = ["batch_size", 3, 224, 224]
        return [inp]

    def get_outputs(self):
        out = MagicMock()
        out.name = "logits"
        out.shape = ["batch_size", len(self._logits[0])]
        return [out]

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
    assert body["validator_loaded"] is True
    assert body["fundus_iqa_loaded"] is True
    assert body["front_eye_iqa_ready"] is True
    assert body["front_eye_suitability_ready"] is True

    with SessionLocal() as db:
        val = db.execute(text("SELECT 1")).scalar_one()
        assert val == 1


def test_corrupted_and_unsupported_images_rejected(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/images/validate",
        files={"file": ("broken.jpg", b"not-a-real-jpeg-payload", "image/jpeg")},
    )
    assert bad.status_code == 400
    assert bad.json()["code"] == "corrupted_image"

    txt = client.post(
        "/api/v1/images/validate",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert txt.status_code == 415
    assert txt.json()["code"] == "unsupported_media_type"


def test_file_size_limit_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 10)
    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("scan.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 413
    assert res.json()["code"] == "file_too_large"


def test_exif_orientation_and_modality_preprocessing() -> None:
    settings = get_settings()
    cfg = load_validator_config(settings.validator_config_path)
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


def test_fundus_iqa_square_padding_bicubic_and_normalization() -> None:
    settings = get_settings()
    cfg = load_fundus_iqa_config(settings.fundus_iqa_preprocessing_path)

    # Non-square RGBA image (120 x 240) filled with white -> square padded to 240 x 240 with black borders
    rect = Image.new("RGBA", (120, 240), color=(255, 255, 255, 255))
    padded = square_pad_rgb(rect)
    assert padded.mode == "RGB"
    assert padded.size == (240, 240)
    # Left border (x=0) must be black (0,0,0), center (x=120) must be white (255,255,255)
    assert padded.getpixel((0, 120)) == (0, 0, 0)
    assert padded.getpixel((120, 120)) == (255, 255, 255)

    tensor = preprocess_fundus_iqa(rect, cfg)
    assert tensor.shape == (1, 3, 224, 224)
    assert tensor.dtype == np.float32
    # Black border normalized at (0, 112): (0 - mean) / std
    assert pytest.approx(tensor[0, 0, 112, 0], abs=1e-3) == -0.485 / 0.229


def test_fundus_iqa_class_mapping_and_softmax() -> None:
    settings = get_settings()
    fundus_iqa = FundusQualityValidator(settings)
    fundus_iqa.input_name = "image"

    img = Image.new("RGB", (300, 200), color=(140, 70, 50))

    # 0=Good, 1=Usable, 2=Reject
    fundus_iqa.session = FakeONNXSession([8.0, 1.0, -4.0])
    res_good = fundus_iqa.assess(img)
    assert res_good.status == "GOOD"
    assert res_good.label == "Good"
    assert pytest.approx(sum(res_good.probabilities.values()), abs=1e-6) == 1.0

    fundus_iqa.session = FakeONNXSession([0.0, 8.0, -4.0])
    res_usable = fundus_iqa.assess(img)
    assert res_usable.status == "USABLE"
    assert res_usable.label == "Usable"

    fundus_iqa.session = FakeONNXSession([-4.0, 0.0, 8.0])
    res_reject = fundus_iqa.assess(img)
    assert res_reject.status == "REJECT"
    assert res_reject.label == "Reject"
    assert len(res_reject.reasons) >= 1


def test_front_eye_iqa_adapter_normalizes_and_cleans_temp_files() -> None:
    adapter = FrontEyeQualityAdapter()

    with patch(
        "app.services.front_eye_quality_check.assess_front_eye_quality",
        return_value={
            "Result": "USABLE",
            "Reasons": "Low overall brightness; Uneven illumination detected",
            "Resolution": "640x480",
            "Brightness": 42.1,
        },
    ) as mock_fn:
        res = adapter.assess_bytes(_make_image_bytes("PNG"))
        assert res.status == "USABLE"
        assert res.label == "Usable"
        assert res.reasons == ["Low overall brightness", "Uneven illumination detected"]
        assert res.metrics["Resolution"] == "640x480"
        called_path = Path(mock_fn.call_args.args[0])
        assert not called_path.exists()  # temp file deleted in finally

    # Unreadable-image output returns Reasons as list[str]
    with patch(
        "app.services.front_eye_quality_check.assess_front_eye_quality",
        return_value={"Result": "REJECT", "Reasons": ["Image cannot be read"]},
    ):
        res_unreadable = adapter.assess_path(Path("does_not_matter.png"))
        assert res_unreadable.status == "REJECT"
        assert res_unreadable.reasons == ["Image cannot be read"]


def test_fundus_good_and_usable_route_to_model_a(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, -5.0, 10.0, -10.0, -10.0])
    validator.input_name = "image"

    fundus_iqa: FundusQualityValidator = client.app.state.fundus_iqa
    fundus_iqa.input_name = "image"
    fundus_iqa.session = FakeONNXSession([8.0, 1.0, -4.0])  # GOOD

    # Ensure front-eye IQA is never called for fundus
    front_mock = MagicMock(spec=FrontEyeQualityAdapter)
    client.app.state.front_eye_iqa = front_mock

    res_good = client.post(
        "/api/v1/images/validate",
        files={"file": ("fundus.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res_good.status_code == 200
    b_good = res_good.json()
    assert b_good["modality"] == "fundus"
    assert b_good["quality_check"] == "completed"
    assert b_good["quality_status"] == "GOOD"
    assert b_good["quality_accepted"] is True
    assert b_good["screening_eligible"] is True
    assert b_good["quality_probabilities"] is not None
    assert b_good["quality_metrics"] is None
    assert b_good["routing"]["selected_destination"] == "model_a"
    assert b_good["routing"]["routing_status"] == "model_unavailable"
    front_mock.assess_path.assert_not_called()

    # USABLE continues with warning
    fundus_iqa.session = FakeONNXSession([0.0, 8.0, -4.0])
    res_usable = client.post(
        "/api/v1/images/validate",
        files={"file": ("fundus2.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res_usable.status_code == 200
    b_usable = res_usable.json()
    assert b_usable["quality_status"] == "USABLE"
    assert b_usable["quality_accepted"] is True
    assert b_usable["screening_eligible"] is True
    assert b_usable["quality_warning"] is not None
    assert b_usable["routing"]["selected_destination"] == "model_a"


def test_fundus_quality_reject_never_reaches_routing(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, -5.0, 10.0, -10.0, -10.0])
    validator.input_name = "image"

    fundus_iqa: FundusQualityValidator = client.app.state.fundus_iqa
    fundus_iqa.input_name = "image"
    fundus_iqa.session = FakeONNXSession([-4.0, 0.0, 8.0])  # REJECT

    routing_mock = MagicMock(spec=ModalityRoutingService)
    client.app.state.routing_service = routing_mock

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("blurry_fundus.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "rejected"
    assert body["modality"] == "fundus"
    assert body["accepted"] is True
    assert body["quality_check"] == "completed"
    assert body["quality_status"] == "REJECT"
    assert body["quality_accepted"] is False
    assert body["screening_eligible"] is False
    assert body["reject_reason"] == "quality_rejected"
    assert body["routing"] is None
    routing_mock.route_and_log.assert_not_called()

    with SessionLocal() as db:
        scan = db.scalar(select(EyeScan).where(EyeScan.id == body["scan_id"]))
        assert scan is not None
        assert scan.validation_status == "rejected"
        assert scan.reject_reason == "quality_rejected"


def test_front_eye_routes_through_front_eye_iqa(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, 10.0, -5.0, -10.0, -10.0])
    validator.input_name = "image"

    fundus_mock = MagicMock(spec=FundusQualityValidator)
    client.app.state.fundus_iqa = fundus_mock

    front_mock = MagicMock(spec=FrontEyeQualityAdapter)
    front_mock.assess_path.return_value = FrontEyeQualityResult(
        status="GOOD",
        label="Good",
        reasons=["No major global quality issue detected"],
        metrics={"Resolution": "256x256", "Brightness": 110.5},
    )
    client.app.state.front_eye_iqa = front_mock

    open_img = np.full((320, 420, 3), (175, 190, 210), dtype=np.uint8)
    _draw_synthetic_open_eye(open_img, 210, 160, 120, 62)
    ok, encoded = cv2.imencode(".jpg", open_img)
    assert ok

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("front.jpg", encoded.tobytes(), "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["modality"] == "front_eye"
    assert body["quality_status"] == "GOOD"
    assert body["quality_probabilities"] is None
    assert body["quality_metrics"]["Resolution"] == "256x256"
    assert body["screening_eligible"] is True
    assert body["routing"]["selected_destination"] == "model_b"
    assert body["routing"]["routing_status"] == "model_unavailable"
    fundus_mock.assess.assert_not_called()
    front_mock.assess_path.assert_called_once()


def test_rejected_modality_skips_both_iqa_services(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-5.0, -5.0, -5.0, 10.0, -5.0])
    validator.input_name = "image"

    fundus_mock = MagicMock(spec=FundusQualityValidator)
    front_mock = MagicMock(spec=FrontEyeQualityAdapter)
    client.app.state.fundus_iqa = fundus_mock
    client.app.state.front_eye_iqa = front_mock

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("non_eye.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "rejected"
    assert body["modality"] == "reject"
    assert body["accepted"] is False
    assert body["quality_check"] == "not_applicable"
    assert body["quality_status"] is None
    assert body["screening_eligible"] is False
    assert body["routing"]["selected_destination"] == "none"
    assert body["routing"]["routing_status"] == "rejected"
    fundus_mock.assess.assert_not_called()
    front_mock.assess_path.assert_not_called()


def test_quality_exception_fails_closed_without_routing(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, -5.0, 10.0, -10.0, -10.0])
    validator.input_name = "image"

    fundus_mock = MagicMock(spec=FundusQualityValidator)
    fundus_mock.assess.side_effect = ModelUnavailableError("Fundus IQA not loaded")
    client.app.state.fundus_iqa = fundus_mock

    routing_mock = MagicMock(spec=ModalityRoutingService)
    client.app.state.routing_service = routing_mock

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("fundus.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 503
    assert res.json()["code"] == "model_unavailable"
    routing_mock.route_and_log.assert_not_called()


def _draw_synthetic_open_eye(
    canvas: np.ndarray, cx: int, cy: int, rx: int, ry: int
) -> None:
    # Bright sclera ellipse
    cv2.ellipse(canvas, (cx, cy), (rx, ry), 0, 0, 360, (238, 235, 232), -1)
    # Dark iris & pupil
    iris_r = max(8, int(min(rx, ry) * 0.62))
    cv2.circle(canvas, (cx, cy), iris_r, (45, 35, 28), -1)
    cv2.circle(canvas, (cx, cy), max(4, int(iris_r * 0.48)), (10, 10, 12), -1)
    # Specular corneal highlight
    cv2.circle(canvas, (cx - max(2, iris_r // 3), cy - max(2, iris_r // 3)), max(2, iris_r // 5), (255, 255, 255), -1)
    # Upper & lower lid borders
    cv2.ellipse(canvas, (cx, cy), (rx, ry), 0, 0, 360, (40, 30, 28), 2)


def test_real_front_eye_suitability_and_opencv_iqa(tmp_path: Path) -> None:
    suitability = FrontEyeSuitabilityValidator()
    suitability.load()
    assert suitability.is_ready is True

    iqa = FrontEyeQualityAdapter()
    assert iqa.is_ready is True

    # 1. Close-up open eye -> SUITABLE and GOOD/USABLE
    open_img = np.full((320, 420, 3), (175, 190, 210), dtype=np.uint8)
    _draw_synthetic_open_eye(open_img, 210, 160, 120, 62)
    open_path = tmp_path / "open_eye.png"
    cv2.imwrite(str(open_path), open_img)
    s_open = suitability.assess_path(open_path)
    assert s_open.suitable is True
    assert s_open.authenticity_status == "not_verified"
    q_open = iqa.assess_path(open_path)
    assert q_open.status in {"GOOD", "USABLE"}

    # 2. Closed eye (skin + thin horizontal lash line, no iris/pupil) -> REJECT
    closed_img = np.full((320, 420, 3), (175, 190, 210), dtype=np.uint8)
    cv2.ellipse(closed_img, (210, 165), (110, 10), 0, 10, 170, (45, 35, 32), 3)
    closed_path = tmp_path / "closed_eye.png"
    cv2.imwrite(str(closed_path), closed_img)
    s_closed = suitability.assess_path(closed_path)
    assert s_closed.suitable is False
    assert s_closed.reason_code in {"eye_closed", "eye_not_visible"}

    # 3. Distant / tiny eye -> REJECT
    distant_img = np.full((480, 640, 3), (175, 190, 210), dtype=np.uint8)
    _draw_synthetic_open_eye(distant_img, 320, 240, 10, 6)
    distant_path = tmp_path / "distant_eye.png"
    cv2.imwrite(str(distant_path), distant_img)
    s_distant = suitability.assess_path(distant_path)
    assert s_distant.suitable is False

    # 4. Legitimate two-eye horizontal photo -> SUITABLE (not rejected as collage)
    two_img = np.full((360, 640, 3), (175, 190, 210), dtype=np.uint8)
    _draw_synthetic_open_eye(two_img, 200, 180, 75, 38)
    _draw_synthetic_open_eye(two_img, 440, 180, 75, 38)
    two_path = tmp_path / "two_eyes.png"
    cv2.imwrite(str(two_path), two_img)
    s_two = suitability.assess_path(two_path)
    assert s_two.suitable is True
    assert s_two.collage_detected is False

    # 5. Four-eye 2x2 collage with divider seams -> REJECT (collage_detected)
    collage_img = np.full((400, 400, 3), (175, 190, 210), dtype=np.uint8)
    for cx, cy in ((100, 100), (300, 100), (100, 300), (300, 300)):
        _draw_synthetic_open_eye(collage_img, cx, cy, 70, 36)
    collage_img[196:204, :] = 255
    collage_img[:, 196:204] = 255
    collage_path = tmp_path / "collage.png"
    cv2.imwrite(str(collage_path), collage_img)
    s_collage = suitability.assess_path(collage_path)
    assert s_collage.suitable is False
    assert s_collage.reason_code == "collage_detected"
    assert s_collage.collage_detected is True

    # 6. Blurry open eye -> OpenCV IQA rejects for blur
    blur_img = cv2.GaussianBlur(open_img, (45, 45), 15)
    blur_path = tmp_path / "blurry_eye.png"
    cv2.imwrite(str(blur_path), blur_img)
    q_blur = iqa.assess_path(blur_path)
    assert q_blur.status == "REJECT"

    # 7. Severely dark eye -> OpenCV IQA rejects for lighting
    dark_img = (open_img * 0.08).astype(np.uint8)
    dark_path = tmp_path / "dark_eye.png"
    cv2.imwrite(str(dark_path), dark_img)
    q_dark = iqa.assess_path(dark_path)
    assert q_dark.status == "REJECT"


def test_front_eye_suitability_reject_blocks_iqa_and_routing(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, 10.0, -5.0, -10.0, -10.0])
    validator.input_name = "image"

    front_iqa_mock = MagicMock(spec=FrontEyeQualityAdapter)
    client.app.state.front_eye_iqa = front_iqa_mock

    routing_mock = MagicMock(spec=ModalityRoutingService)
    client.app.state.routing_service = routing_mock

    # Blank skin-colored image -> rejected by suitability (eye_not_visible / eye_closed)
    blank = Image.new("RGB", (320, 240), color=(180, 160, 150))
    buf = io.BytesIO()
    blank.save(buf, format="PNG")

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("blank.png", buf.getvalue(), "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "rejected"
    assert body["modality"] == "front_eye"
    assert body["quality_status"] == "REJECT"
    assert body["screening_eligible"] is False
    assert body["routing"] is None
    assert body["authenticity_status"] == "not_verified"
    front_iqa_mock.assess_path.assert_not_called()
    routing_mock.route_and_log.assert_not_called()


def test_front_eye_suitability_exception_fails_closed(client: TestClient) -> None:
    validator: ONNXModalityValidator = client.app.state.modality_validator
    validator.session = FakeONNXSession([-10.0, 10.0, -5.0, -10.0, -10.0])
    validator.input_name = "image"

    suit_mock = MagicMock(spec=FrontEyeSuitabilityValidator)
    suit_mock.assess_path.side_effect = ModelUnavailableError("Suitability error")
    client.app.state.front_eye_suitability = suit_mock

    routing_mock = MagicMock(spec=ModalityRoutingService)
    client.app.state.routing_service = routing_mock

    res = client.post(
        "/api/v1/images/validate",
        files={"file": ("front.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert res.status_code == 503
    assert res.json()["code"] == "model_unavailable"
    routing_mock.route_and_log.assert_not_called()


def test_real_onnx_sessions_load_and_infer() -> None:
    settings = get_settings()

    modality_v = ONNXModalityValidator(settings)
    modality_v.load()
    assert modality_v.is_loaded is True

    fundus_v = FundusQualityValidator(settings)
    fundus_v.load()
    assert fundus_v.is_loaded is True

    img = Image.new("RGB", (320, 240), color=(20, 20, 20))
    mod_pred = modality_v.predict(img)
    assert mod_pred.modality in {"fundus", "front_eye", "reject"}

    fq_pred = fundus_v.assess(img)
    assert fq_pred.status in {"GOOD", "USABLE", "REJECT"}
    assert pytest.approx(sum(fq_pred.probabilities.values()), abs=1e-5) == 1.0
