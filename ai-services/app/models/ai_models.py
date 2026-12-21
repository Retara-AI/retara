from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# Lightweight external table references owned by Django migrations.
# Alembic env.py excludes tables marked info={"external": True} so Django tables
# are never created, altered, or dropped by Alembic.
accounts_user_table = Table(
    "accounts_user",
    Base.metadata,
    Column("id", BigInteger, primary_key=True),
    info={"external": True},
)

accounts_consentrecord_table = Table(
    "accounts_consentrecord",
    Base.metadata,
    Column("id", BigInteger, primary_key=True),
    info={"external": True},
)


class AIModel(Base):
    __tablename__ = "ai_model"
    __table_args__ = (UniqueConstraint("name", "version", name="uq_ai_model_name_version"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(30), nullable=False)
    task: Mapped[str] = mapped_column(String(40), nullable=False)
    weights_storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    weights_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    validated_scans: Mapped[list[EyeScan]] = relationship(back_populates="validation_model")


class EyeScan(Base):
    __tablename__ = "eye_scan"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # Adapted from ERD patient_id/consent_id because Sprint 1 PostgreSQL uses
    # Django-owned accounts_user and accounts_consentrecord.
    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("accounts_user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    consent_record_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("accounts_consentrecord.id", ondelete="SET NULL"),
        nullable=True,
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    image_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    eye_side: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="upload")
    device_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(40), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width_px: Mapped[int] = mapped_column(Integer, nullable=False)
    height_px: Mapped[int] = mapped_column(Integer, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(20), nullable=False)
    validation_label: Mapped[str | None] = mapped_column(String(20), nullable=True)
    validation_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_model_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("ai_model.id", ondelete="SET NULL"),
        nullable=True,
    )
    reject_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    validation_model: Mapped[AIModel | None] = relationship(back_populates="validated_scans")
    routing_logs: Mapped[list[RoutingLog]] = relationship(back_populates="scan")


class RoutingLog(Base):
    __tablename__ = "routing_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scan_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("eye_scan.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    modality: Mapped[str] = mapped_column(String(20), nullable=False)
    selected_destination: Mapped[str] = mapped_column(String(32), nullable=False)
    routing_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    scan: Mapped[EyeScan | None] = relationship(back_populates="routing_logs")
