"""SQLAlchemy engine, session, and declarative base."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {"connect_timeout": 3}
pool_options = {} if settings.database_url.startswith("sqlite") else {
    "pool_size": settings.database_pool_size,
    "max_overflow": settings.database_max_overflow,
    "pool_timeout": settings.database_pool_timeout_seconds,
}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True, **pool_options)


def configure_sqlite_foreign_keys(sqlalchemy_engine) -> None:
    """Enable SQLite FK enforcement to match declared cascades and production behavior."""
    if sqlalchemy_engine.dialect.name != "sqlite":
        return

    @event.listens_for(sqlalchemy_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


configure_sqlite_foreign_keys(engine)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
