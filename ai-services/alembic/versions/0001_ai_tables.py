"""Create AI-service-owned tables: ai_model, eye_scan, routing_logs

Revision ID: 0001_ai_tables
Revises:
Create Date: 2026-12-21
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_ai_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_model",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=30), nullable=False),
        sa.Column("task", sa.String(length=40), nullable=False),
        sa.Column("weights_storage_key", sa.String(length=255), nullable=False),
        sa.Column("weights_sha256", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "version", name="uq_ai_model_name_version"),
    )

    op.create_table(
        "eye_scan",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("consent_record_id", sa.BigInteger(), nullable=True),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("image_type", sa.String(length=20), nullable=True),
        sa.Column("eye_side", sa.String(length=20), nullable=False, server_default="unknown"),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="upload"),
        sa.Column("device_model", sa.String(length=80), nullable=True),
        sa.Column("mime_type", sa.String(length=40), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("validation_status", sa.String(length=20), nullable=False),
        sa.Column("validation_label", sa.String(length=20), nullable=True),
        sa.Column("validation_confidence", sa.Float(), nullable=True),
        sa.Column("validation_model_id", sa.BigInteger(), nullable=True),
        sa.Column("reject_reason", sa.String(length=40), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["accounts_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["consent_record_id"], ["accounts_consentrecord.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["validation_model_id"], ["ai_model.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eye_scan_user_id", "eye_scan", ["user_id"], unique=False)
    op.create_index("ix_eye_scan_sha256", "eye_scan", ["sha256"], unique=False)

    op.create_table(
        "routing_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=True),
        sa.Column("modality", sa.String(length=20), nullable=False),
        sa.Column("selected_destination", sa.String(length=32), nullable=False),
        sa.Column("routing_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["scan_id"], ["eye_scan.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_routing_logs_request_id", "routing_logs", ["request_id"], unique=False)
    op.create_index("ix_routing_logs_scan_id", "routing_logs", ["scan_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_routing_logs_scan_id", table_name="routing_logs")
    op.drop_index("ix_routing_logs_request_id", table_name="routing_logs")
    op.drop_table("routing_logs")

    op.drop_index("ix_eye_scan_sha256", table_name="eye_scan")
    op.drop_index("ix_eye_scan_user_id", table_name="eye_scan")
    op.drop_table("eye_scan")

    op.drop_table("ai_model")
