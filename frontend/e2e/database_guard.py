"""Fail-closed database bootstrap and controlled failure hooks for browser E2E."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def isolated_database_path() -> tuple[Path, Path]:
    root_value = os.environ.get("E2E_TMP_ROOT")
    if not root_value:
        raise RuntimeError("E2E temporary root is not configured.")

    root = Path(root_value).resolve(strict=True)
    if not root.is_dir() or not root.name.startswith("mindful-ai-e2e-"):
        raise RuntimeError("E2E temporary root is not a recognized isolated directory.")

    database_url = os.environ.get("DATABASE_URL", "")
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise RuntimeError("E2E database must be a file-backed SQLite database.")

    database = Path(url.database).resolve()
    if database == root or root not in database.parents or database.name != "e2e.sqlite3":
        raise RuntimeError("E2E database path is outside its isolated temporary root.")
    if database.name.lower() in {"mindful_campus.db", "mindful_ci.db", "development.db", "production.db"}:
        raise RuntimeError("E2E database path conflicts with a protected database name.")
    if os.environ.get("ENVIRONMENT", "").lower() != "test":
        raise RuntimeError("E2E backend must run with ENVIRONMENT=test.")

    model_value = os.environ.get("MODEL_DIR", "")
    model_dir = Path(model_value).resolve()
    if (
        root not in model_dir.parents
        or model_dir.name != "empty-model-dir"
        or not model_dir.is_dir()
        or any(model_dir.iterdir())
    ):
        raise RuntimeError("E2E model directory must be isolated and empty.")

    return root, database


def initialize() -> None:
    _, database = isolated_database_path()
    if database.exists():
        raise RuntimeError("Refusing to reuse an existing E2E database file.")

    # Run the same migrations as deployment, only against the guarded path.
    from alembic import command
    from alembic.config import Config
    from backend.app.database import engine

    if Path(engine.url.database).resolve() != database:
        raise RuntimeError("Backend SQLAlchemy engine does not target the guarded E2E database.")
    config = Config(str(Path(__file__).resolve().parents[2] / "backend" / "alembic.ini"))
    command.upgrade(config, "head")


def install_delete_failure() -> None:
    _, database = isolated_database_path()
    if not database.is_file():
        raise RuntimeError("Guarded E2E database is missing.")

    import sqlite3

    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """CREATE TRIGGER e2e_abort_refresh_token_delete
            BEFORE DELETE ON refresh_tokens
            BEGIN SELECT RAISE(ABORT, 'controlled E2E deletion failure'); END"""
        )
        connection.commit()
    finally:
        connection.close()


if __name__ == "__main__":
    try:
        command = sys.argv[1] if len(sys.argv) == 2 else ""
        if command == "init":
            initialize()
        elif command == "fail-delete":
            install_delete_failure()
        else:
            raise RuntimeError("Expected one supported E2E database command.")
    except Exception as exc:
        # Keep paths, credentials, and database details out of command output.
        print(f"E2E database guard failed: {exc.__class__.__name__}", file=sys.stderr)
        raise SystemExit(2)
