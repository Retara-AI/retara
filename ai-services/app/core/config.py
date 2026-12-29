from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), str(BASE_DIR.parent / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Retara AI Services"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # PostgreSQL (shared with Django backend; Alembic owns only AI tables)
    POSTGRES_DB: str = "retara"
    POSTGRES_USER: str = "retara"
    POSTGRES_PASSWORD: str = "retara_dev_password"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    AI_DATABASE_URL: str | None = None

    # Modality validator & IQA model bundles
    VALIDATOR_MODEL_DIR: Path = BASE_DIR / "app" / "models" / "retara_validator"
    FUNDUS_IQA_MODEL_DIR: Path = BASE_DIR / "app" / "models" / "fundus_quality_check"

    # Upload & local storage settings
    UPLOAD_STORAGE_DIR: Path = BASE_DIR / "storage" / "uploads"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB
    ALLOWED_IMAGE_MIME_TYPES: tuple[str, ...] = (
        "image/jpeg",
        "image/png",
        "image/webp",
    )

    # CORS
    CORS_ALLOWED_ORIGINS: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"
    )

    @property
    def database_url(self) -> str:
        if self.AI_DATABASE_URL:
            return self.AI_DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def validator_config_path(self) -> Path:
        return self.VALIDATOR_MODEL_DIR / "config.json"

    @property
    def validator_onnx_path(self) -> Path:
        return self.VALIDATOR_MODEL_DIR / "retara_validator.onnx"

    @property
    def fundus_iqa_onnx_path(self) -> Path:
        return self.FUNDUS_IQA_MODEL_DIR / "retara_fundus_iqa.onnx"

    @property
    def fundus_iqa_preprocessing_path(self) -> Path:
        return self.FUNDUS_IQA_MODEL_DIR / "preprocessing.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
