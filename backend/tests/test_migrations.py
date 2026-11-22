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
            str(ROOT / "backend" / "alembic.ini"),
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
        connection.exec_driver_sql("DROP TABLE counselor_student_assignments")
        connection.exec_driver_sql("DROP TABLE consent_events")
        connection.exec_driver_sql("ALTER TABLE risk_predictions DROP COLUMN consent_event_ids")
        connection.exec_driver_sql("DROP INDEX ix_refresh_tokens_family_id")
        connection.exec_driver_sql("ALTER TABLE refresh_tokens DROP COLUMN family_id")
        connection.execute(
            User.__table__.insert().values(
                email="legacy@example.com",
                password_hash="hash",
                full_name="Legacy User",
                role="student",
                is_active=True,
            )
        )
        connection.exec_driver_sql(
            "INSERT INTO consents (user_id, is_active, version, given_at) "
            "SELECT id, 1, 'legacy-2026', CURRENT_TIMESTAMP FROM users "
            "WHERE email = 'legacy@example.com'"
        )

    run_migrations(database_url)
    run_migrations(database_url)

    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone() == ("0011_counselor_student_assignments",)
        assert connection.execute(
            "SELECT email FROM users"
        ).fetchone() == ("legacy@example.com",)
        assert connection.execute("SELECT is_active, version FROM consents").fetchone() == (1, "legacy-2026")
        assert connection.execute("SELECT COUNT(*) FROM consent_events").fetchone() == (0,)
        assert "consent_event_ids" in {row[1] for row in connection.execute("PRAGMA table_info(risk_predictions)")}
        assert "family_id" in {row[1] for row in connection.execute("PRAGMA table_info(refresh_tokens)")}
        assert "counselor_student_assignments" in {
            row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }


def test_fresh_sqlite_database_runs_all_migrations(tmp_path):
    database_path = tmp_path / "fresh.db"
    run_migrations(f"sqlite:///{database_path.as_posix()}")

    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone() == ("0011_counselor_student_assignments",)
        assert {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        } >= {"users", "consents", "consent_events", "survey_responses", "risk_predictions", "guardian_settings", "focus_sessions", "journal_entries", "wellbeing_goals", "study_tasks", "planner_preferences", "distraction_logs", "counselor_student_assignments"}
