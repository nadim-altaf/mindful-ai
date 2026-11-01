import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine

from backend.app.database import Base
from backend.app.models import User


ROOT = Path(__file__).resolve().parents[2]


def run_migrations(database_url: str) -> None:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "backend\\alembic.ini",
            "upgrade",
            "head",
        ],
        cwd=ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )


def test_legacy_sqlite_schema_is_reconciled_without_losing_data(tmp_path):
    database_path = tmp_path / "legacy.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            User.__table__.insert().values(
                email="legacy@example.com",
                password_hash="hash",
                full_name="Legacy User",
                role="student",
                is_active=True,
            )
        )

    run_migrations(database_url)
    run_migrations(database_url)

    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone() == ("0006_study_planner",)
        assert connection.execute(
            "SELECT email FROM users"
        ).fetchone() == ("legacy@example.com",)


def test_fresh_sqlite_database_runs_all_migrations(tmp_path):
    database_path = tmp_path / "fresh.db"
    run_migrations(f"sqlite:///{database_path.as_posix()}")

    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone() == ("0006_study_planner",)
        assert {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        } >= {"users", "consents", "survey_responses", "risk_predictions", "guardian_settings", "focus_sessions", "journal_entries", "wellbeing_goals", "study_tasks", "planner_preferences", "distraction_logs"}
