from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings

_SAFE_EXT_RE = re.compile(r"[^a-z0-9]")

_MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


@dataclass(frozen=True)
class StoredImage:
    storage_key: str
    sha256: str
    file_size_bytes: int


class LocalImageStorage:
    """Configurable local filesystem storage for uploaded eye scan images."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def save(self, data: bytes, mime_type: str, original_filename: str | None = None) -> StoredImage:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        sha256_hex = hashlib.sha256(data).hexdigest()

        ext = _MIME_TO_EXT.get(mime_type, "bin")
        if original_filename and "." in original_filename:
            raw_ext = original_filename.rsplit(".", 1)[-1].lower()
            cleaned = _SAFE_EXT_RE.sub("", raw_ext)
            if cleaned in {"jpg", "jpeg", "png", "webp"}:
                ext = cleaned

        key = f"scans/{uuid.uuid4().hex}.{ext}"
        target = (self.base_dir / key).resolve()
        # Prevent path traversal outside base_dir
        if self.base_dir.resolve() not in target.parents:
            raise ValueError("Invalid storage path.")

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return StoredImage(
            storage_key=key,
            sha256=sha256_hex,
            file_size_bytes=len(data),
        )

    def resolve_path(self, storage_key: str) -> Path:
        target = (self.base_dir / storage_key).resolve()
        if self.base_dir.resolve() not in target.parents:
            raise ValueError("Invalid storage path.")
        return target

    def delete(self, storage_key: str) -> None:
        target = (self.base_dir / storage_key).resolve()
        if self.base_dir.resolve() in target.parents and target.is_file():
            target.unlink(missing_ok=True)


def get_image_storage(settings: Settings) -> LocalImageStorage:
    return LocalImageStorage(settings.UPLOAD_STORAGE_DIR)
