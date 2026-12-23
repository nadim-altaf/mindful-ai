"""Operational checks use only isolated, temporary databases."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.main import app
from backend.app.operations import database_is_current, expected_migration_heads


def test_readiness_requires_current_migrations(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'operations.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("ENVIRONMENT", "test")
    from backend.app.config import get_settings

    get_settings.cache_clear()
    engine = create_engine(url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))

    def isolated_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = isolated_db
    try:
        with TestClient(app) as client:
            assert client.get("/api/health").status_code == 200
            assert client.get("/api/ready").status_code == 503
            command.upgrade(config, "head")
            assert client.get("/api/ready").status_code == 200
        with Session(engine) as db:
            assert database_is_current(db)
        assert expected_migration_heads()
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
        get_settings.cache_clear()


def test_readiness_failure_does_not_expose_database_details():
    def broken_db():
        raise RuntimeError("sensitive database detail")

    app.dependency_overrides[get_db] = broken_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/ready")
        assert response.status_code == 500
        assert "sensitive" not in response.text
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_database_failure_is_unavailable_and_logs_no_exception_details(monkeypatch, capsys):
    def unavailable(_db):
        raise OperationalError("private query", {}, Exception("private connection details"))

    monkeypatch.setattr("backend.app.main.database_is_current", unavailable)
    with TestClient(app) as client:
        response = client.get("/api/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "Service is not ready."}
    output = capsys.readouterr()
    assert "readiness_check_failed" in output.out
    assert "private" not in output.out + output.err
