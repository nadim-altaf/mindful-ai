from logging.config import fileConfig

from alembic import context
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import engine_from_config, inspect, pool, text

from app.config import get_settings
from app.database import Base
from app import models  # noqa: F401

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
target_metadata = Base.metadata


def reconcile_legacy_sqlite_schema(connection) -> None:
    """Adopt a complete pre-Alembic schema only after an exact schema check."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    version_table = "alembic_version"
    current_versions = (
        set(connection.execute(text(f"SELECT version_num FROM {version_table}")).scalars())
        if version_table in tables
        else set()
    )
    application_tables = tables - {version_table}

    if current_versions or not application_tables:
        return

    differences = compare_metadata(
        MigrationContext.configure(connection),
        target_metadata,
    )
    allowed_legacy_migration_deltas = all(
        (difference[0] == "add_table" and difference[1].name == "consent_events")
        or (difference[0] == "add_index" and difference[1].table.name == "consent_events")
        or (difference[0] == "add_table" and difference[1].name == "counselor_student_assignments")
        or (difference[0] == "add_index" and difference[1].table.name == "counselor_student_assignments")
        or (difference[0] == "add_column" and difference[2] == "risk_predictions" and difference[3].name == "consent_event_ids")
        or (difference[0] == "add_column" and difference[2] == "risk_predictions" and difference[3].name == "model_version")
        or (difference[0] == "add_column" and difference[2] == "model_registry" and difference[3].name == "provenance_sha256")
        or (difference[0] == "add_column" and difference[2] == "refresh_tokens" and difference[3].name == "family_id")
        or (difference[0] == "add_index" and difference[1].table.name == "refresh_tokens" and difference[1].name == "ix_refresh_tokens_family_id")
        or (difference[0] == "add_column" and difference[2] == "device_usage_summaries" and difference[3].name == "idempotency_key")
        or (difference[0] == "add_index" and difference[1].table.name == "device_usage_summaries" and difference[1].name == "uq_device_usage_user_idempotency_key")
        for difference in differences
    )
    added_legacy_consent_table = any(
        difference[0] == "add_table" and difference[1].name == "consent_events"
        for difference in differences
    )
    legacy_consent_schema = (
        added_legacy_consent_table
        and "consents" in application_tables
        and allowed_legacy_migration_deltas
    )
    if differences and not legacy_consent_schema:
        raise RuntimeError(
            "Existing SQLite schema is not an exact match for the current "
            "application schema; refusing to stamp Alembic history. "
            "Inspect the database before applying migrations."
        )

    head_revision = "0007_device_usage" if legacy_consent_schema else ScriptDirectory.from_config(config).get_current_head()
    if head_revision is None:
        raise RuntimeError("No Alembic head revision is configured.")

    if version_table not in tables:
        connection.execute(
            text(
                "CREATE TABLE alembic_version "
                "(version_num VARCHAR(32) NOT NULL)"
            )
        )
    connection.execute(
        text(
            "INSERT INTO alembic_version (version_num) "
            "VALUES (:version_num)"
        ),
        {"version_num": head_revision},
    )
    connection.commit()


def run_migrations_offline() -> None:
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if connection.dialect.name == "sqlite":
            reconcile_legacy_sqlite_schema(connection)
        elif connection.dialect.name == "postgresql":
            # Alembic defaults to VARCHAR(32), but the existing 0011 revision
            # identifier is longer. PostgreSQL enforces the declared length.
            inspector = inspect(connection)
            if not inspector.has_table("alembic_version"):
                connection.execute(text(
                    "CREATE TABLE alembic_version "
                    "(version_num VARCHAR(128) NOT NULL PRIMARY KEY)"
                ))
            else:
                version_column = next(
                    column for column in inspector.get_columns("alembic_version")
                    if column["name"] == "version_num"
                )
                length = getattr(version_column["type"], "length", None)
                if length is not None and length < 128:
                    connection.execute(text(
                        "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)"
                    ))
            connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
