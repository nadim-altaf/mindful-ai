"""Operational checks and allowlisted, non-sensitive service events."""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.orm import Session
import structlog


structlog.configure(processors=[
    structlog.processors.TimeStamper(fmt="iso", utc=True),
    structlog.processors.add_log_level,
    structlog.processors.JSONRenderer(),
])
logger = structlog.get_logger("mindful.operations")


def operational_event(event: str, *, route: str | None = None, status: int | None = None, reason: str | None = None) -> None:
    """Call only with fixed event names, route templates and operational counts."""
    fields = {key: value for key, value in {"route": route, "status": status, "reason": reason}.items() if value is not None}
    logger.info(event, **fields)


@lru_cache
def expected_migration_heads() -> frozenset[str]:
    config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    return frozenset(ScriptDirectory.from_config(Config(str(config_path))).get_heads())


def database_is_current(db: Session) -> bool:
    """Check the actual revision without changing the database."""
    heads = expected_migration_heads()
    return bool(heads) and frozenset(MigrationContext.configure(db.connection()).get_current_heads()) == heads
