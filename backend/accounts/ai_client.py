from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from django.conf import settings


@dataclass(frozen=True)
class AIServiceResponse:
    status_code: int
    payload: dict[str, Any]


class AIServiceUnavailableError(Exception):
    """Raised when the internal FastAPI AI service cannot be reached."""


def _build_multipart_body(
    *,
    fields: dict[str, str],
    file_field_name: str,
    filename: str,
    content_type: str,
    file_bytes: bytes,
) -> tuple[bytes, str]:
    boundary = f"----RetaraBoundary{uuid.uuid4().hex}"
    chunks: list[bytes] = []

    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8")
        )
        chunks.append(f"{value}\r\n".encode("utf-8"))

    safe_name = filename.replace('"', "").replace("\r", "").replace("\n", "") or "scan.jpg"
    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        (
            f'Content-Disposition: form-data; name="{file_field_name}"; '
            f'filename="{safe_name}"\r\n'
        ).encode("utf-8")
    )
    chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
    chunks.append(file_bytes)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))

    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def forward_image_validation(
    *,
    file_bytes: bytes,
    filename: str,
    content_type: str,
    user_id: int,
    consent_record_id: int | None,
    eye_side: str,
    source: str,
    device_model: str | None = None,
) -> AIServiceResponse:
    base_url = getattr(settings, "AI_SERVICE_URL", "http://localhost:8001").rstrip("/")
    timeout = int(getattr(settings, "AI_SERVICE_TIMEOUT_SECONDS", 15))
    endpoint = f"{base_url}/api/v1/images/validate"

    fields: dict[str, str] = {
        "user_id": str(user_id),
        "eye_side": eye_side,
        "source": source,
    }
    if consent_record_id is not None:
        fields["consent_record_id"] = str(consent_record_id)
    if device_model:
        fields["device_model"] = device_model

    body, multipart_ct = _build_multipart_body(
        fields=fields,
        file_field_name="file",
        filename=filename,
        content_type=content_type,
        file_bytes=file_bytes,
    )

    req = urllib_request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": multipart_ct,
            "Accept": "application/json",
        },
    )

    try:
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return AIServiceResponse(status_code=resp.status, payload=json.loads(raw))
    except urllib_error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {
                "status": "error",
                "code": "ai_service_error",
                "message": "Image validation failed.",
            }
        return AIServiceResponse(status_code=exc.code, payload=parsed)
    except (urllib_error.URLError, TimeoutError, OSError) as exc:
        raise AIServiceUnavailableError("AI validation service is currently unavailable.") from exc
