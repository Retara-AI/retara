from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.database import Base
import app.models  # noqa: F401 - register AI-owned SQLAlchemy models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata

# Tables owned by Alembic in ai-services (Django owns all other tables in public schema)
AI_OWNED_TABLES = frozenset({"ai_model", "eye_scan", "routing_logs"})
VERSION_TABLE = "alembic_version_ai"


def include_object(object_, name, type_, reflected, compare_to):
    if type_ == "table":
        if getattr(object_, "info", None) and object_.info.get("external"):
            return False
        return name in AI_OWNED_TABLES
    if type_ in {"index", "unique_constraint", "foreign_key_constraint"}:
        table = getattr(object_, "table", None)
        if table is not None:
            return table.name in AI_OWNED_TABLES
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table=VERSION_TABLE,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table=VERSION_TABLE,
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
