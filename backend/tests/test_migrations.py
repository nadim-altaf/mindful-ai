import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from backend.app.database import Base, configure_sqlite_foreign_keys
from backend.app.models import User


ROOT = Path(__file__).resolve().parents[2]


def run_migrations(database_url: str, revision: str = "head") -> None:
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
            revision,
        ],
        cwd=ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )


def downgrade_migrations(database_url: str, revision: str) -> None:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ROOT / "backend" / "alembic.ini"), "downgrade", revision],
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
        connection.exec_driver_sql("ALTER TABLE risk_predictions DROP COLUMN model_version")
        connection.exec_driver_sql("ALTER TABLE model_registry DROP COLUMN provenance_sha256")
        connection.exec_driver_sql("DROP INDEX ix_refresh_tokens_family_id")
        connection.exec_driver_sql("ALTER TABLE refresh_tokens DROP COLUMN family_id")
        connection.exec_driver_sql("DROP INDEX uq_device_usage_user_idempotency_key")
        connection.exec_driver_sql("ALTER TABLE device_usage_summaries DROP COLUMN idempotency_key")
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
        ).fetchone() == ("0013_device_usage_idempotency",)
        assert connection.execute(
            "SELECT email FROM users"
        ).fetchone() == ("legacy@example.com",)
        assert connection.execute("SELECT is_active, version FROM consents").fetchone() == (1, "legacy-2026")
        assert connection.execute("SELECT COUNT(*) FROM consent_events").fetchone() == (0,)
        assert "consent_event_ids" in {row[1] for row in connection.execute("PRAGMA table_info(risk_predictions)")}
        assert "model_version" in {row[1] for row in connection.execute("PRAGMA table_info(risk_predictions)")}
        assert "provenance_sha256" in {row[1] for row in connection.execute("PRAGMA table_info(model_registry)")}
        assert "family_id" in {row[1] for row in connection.execute("PRAGMA table_info(refresh_tokens)")}
        assert "idempotency_key" in {row[1] for row in connection.execute("PRAGMA table_info(device_usage_summaries)")}
        assert "counselor_student_assignments" in {
            row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }


def test_unversioned_partial_granular_schema_is_refused_instead_of_stamped_at_head(tmp_path):
    database_path = tmp_path / "unversioned-partial.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    run_migrations(database_url, "0009_prediction_lineage")
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
            "VALUES ('synthetic-partial@example.invalid', 'test-hash', 'Synthetic', 'student', 1, 0)"
        )
        connection.execute("DROP TABLE alembic_version")
        connection.commit()

    try:
        run_migrations(database_url)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("An unversioned partial schema was stamped as current")

    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT email FROM users WHERE id = 1").fetchone() == (
            "synthetic-partial@example.invalid",
        )
        assert connection.execute("SELECT name FROM sqlite_master WHERE name='alembic_version'").fetchone() is None
        assert connection.execute("SELECT name FROM sqlite_master WHERE name='counselor_student_assignments'").fetchone() is None
        assert "consent_event_ids" in {row[1] for row in connection.execute("PRAGMA table_info(risk_predictions)")}
        assert "family_id" not in {row[1] for row in connection.execute("PRAGMA table_info(refresh_tokens)")}


def test_fresh_sqlite_database_runs_all_migrations(tmp_path):
    database_path = tmp_path / "fresh.db"
    run_migrations(f"sqlite:///{database_path.as_posix()}")

    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone() == ("0013_device_usage_idempotency",)
        assert {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        } >= {"users", "consents", "consent_events", "survey_responses", "risk_predictions", "guardian_settings", "focus_sessions", "journal_entries", "wellbeing_goals", "study_tasks", "planner_preferences", "distraction_logs", "counselor_student_assignments"}


def test_revision_0010_upgrades_to_head_without_losing_existing_rows(tmp_path):
    database_path = tmp_path / "revision-0010.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    run_migrations(database_url, "0010_refresh_session_families")

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
            "VALUES ('synthetic-0010@example.invalid', 'test-hash', 'Synthetic', 'student', 1, 0)"
        )
        connection.execute(
            "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) "
            "VALUES (1, 'synthetic-token-hash', '2099-01-01 00:00:00')"
        )
        connection.execute(
            "INSERT INTO device_usage_summaries (user_id, captured_at, total_minutes, social_minutes, app_breakdown, source) "
            "VALUES (1, '2026-11-01 10:00:00', 10, 2, '{}', 'android_usage_stats')"
        )
        connection.commit()

    run_migrations(database_url)

    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            "0013_device_usage_idempotency",
        )
        assert connection.execute("SELECT email FROM users WHERE id = 1").fetchone() == (
            "synthetic-0010@example.invalid",
        )
        assert connection.execute("SELECT token_hash, family_id FROM refresh_tokens WHERE id = 1").fetchone() == (
            "synthetic-token-hash",
            None,
        )
        assert connection.execute("SELECT COUNT(*) FROM counselor_student_assignments").fetchone() == (0,)
        assert connection.execute("SELECT total_minutes, idempotency_key FROM device_usage_summaries WHERE user_id = 1").fetchone() == (10, None)


def test_revision_0012_adds_unique_user_scoped_key_and_downgrade_preserves_usage(tmp_path):
    database_path = tmp_path / "revision-0012-usage.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    run_migrations(database_url, "0012_model_provenance_lineage")
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
            "VALUES ('synthetic-usage@example.invalid', 'test-hash', 'Synthetic', 'student', 1, 0)"
        )
        connection.execute(
            "INSERT INTO device_usage_summaries (user_id, captured_at, total_minutes, social_minutes, app_breakdown, source) "
            "VALUES (1, '2026-11-01 10:00:00', 10, 2, '{}', 'android_usage_stats')"
        )
        connection.commit()

    run_migrations(database_url)
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT total_minutes, idempotency_key FROM device_usage_summaries").fetchone() == (10, None)
        connection.execute(
            "UPDATE device_usage_summaries SET idempotency_key='294eb2b9-1102-4b2c-950a-10e03ab08e14' WHERE id=1"
        )
        connection.commit()
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO device_usage_summaries (user_id, captured_at, total_minutes, social_minutes, app_breakdown, source, idempotency_key) "
                "VALUES (1, '2026-11-02 10:00:00', 5, 2, '{}', 'android_usage_stats', '294eb2b9-1102-4b2c-950a-10e03ab08e14')"
            )

    downgrade_migrations(database_url, "0012_model_provenance_lineage")
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT total_minutes FROM device_usage_summaries WHERE id=1").fetchone() == (10,)
        assert "idempotency_key" not in {row[1] for row in connection.execute("PRAGMA table_info(device_usage_summaries)")}
        assert connection.execute("SELECT model_version FROM risk_predictions").fetchone() is None


def test_migrations_preserve_representative_legacy_records_and_do_not_invent_consent(tmp_path):
    database_path = tmp_path / "legacy-records.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    run_migrations(database_url, "0003_login_lockout")

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
            "VALUES ('synthetic-legacy@example.invalid', 'test-hash', 'Synthetic Legacy', 'student', 1, 0)"
        )
        connection.execute(
            "INSERT INTO consents (user_id, is_active, version) VALUES (1, 1, 'legacy-consent')"
        )
        connection.execute(
            "INSERT INTO survey_responses (user_id, phq9_total, gad7_total, phq9_item_9) VALUES (1, 7, 5, 0)"
        )
        connection.execute(
            "INSERT INTO risk_predictions "
            "(user_id, stress_risk, anxiety_risk, depression_risk, confidence, top_factors, reviewed_by_counselor) "
            "VALUES (1, 'Moderate', 'Low', 'Low', '{}', '{}', 0)"
        )
        connection.execute(
            "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) "
            "VALUES (1, 'synthetic-legacy-token', '2099-01-01 00:00:00')"
        )
        connection.commit()

    run_migrations(database_url)

    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT email FROM users WHERE id = 1").fetchone() == (
            "synthetic-legacy@example.invalid",
        )
        assert connection.execute("SELECT is_active, version FROM consents WHERE user_id = 1").fetchone() == (
            1,
            "legacy-consent",
        )
        assert connection.execute(
            "SELECT phq9_total, gad7_total, phq9_item_9 FROM survey_responses WHERE user_id = 1"
        ).fetchone() == (7, 5, 0)
        assert connection.execute(
            "SELECT stress_risk, anxiety_risk, depression_risk, consent_event_ids, model_version FROM risk_predictions WHERE user_id = 1"
        ).fetchone() == ("Moderate", "Low", "Low", "{}", None)
        assert connection.execute(
            "SELECT token_hash, family_id FROM refresh_tokens WHERE user_id = 1"
        ).fetchone() == ("synthetic-legacy-token", None)
        assert connection.execute("SELECT COUNT(*) FROM consent_events").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM counselor_student_assignments").fetchone() == (0,)
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_unversioned_database_with_unexpected_schema_is_not_stamped_or_changed(tmp_path):
    database_path = tmp_path / "unexpected-schema.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE counselor_student_assignments")
        connection.exec_driver_sql("DROP TABLE consent_events")
        connection.exec_driver_sql("ALTER TABLE risk_predictions DROP COLUMN consent_event_ids")
        connection.exec_driver_sql("DROP INDEX ix_refresh_tokens_family_id")
        connection.exec_driver_sql("ALTER TABLE refresh_tokens DROP COLUMN family_id")
        connection.exec_driver_sql("CREATE TABLE unexpected_legacy_data (id INTEGER PRIMARY KEY, marker TEXT)")
        connection.exec_driver_sql("INSERT INTO unexpected_legacy_data (marker) VALUES ('preserve-me')")

    with sqlite3.connect(database_path) as connection:
        before_tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()

    try:
        run_migrations(database_url)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("Unexpected unversioned schema was accepted")

    with sqlite3.connect(database_path) as connection:
        after_tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        assert after_tables == before_tables
        assert connection.execute(
            "SELECT marker FROM unexpected_legacy_data"
        ).fetchone() == ("preserve-me",)
        assert connection.execute("SELECT name FROM sqlite_master WHERE name='alembic_version'").fetchone() is None
    engine.dispose()


def test_sqlite_assignment_constraints_regrant_and_foreign_key_actions(tmp_path):
    database_path = tmp_path / "assignment-integrity.db"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    configure_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)

    with engine.begin() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        for user_id, email, role in (
            (1, "synthetic-counselor@example.invalid", "counselor"),
            (2, "synthetic-student@example.invalid", "student"),
            (3, "synthetic-admin@example.invalid", "admin"),
        ):
            connection.exec_driver_sql(
                "INSERT INTO users (id, email, password_hash, full_name, role, is_active, failed_login_attempts) "
                "VALUES (?, ?, 'test-hash', 'Synthetic', ?, 1, 0)",
                (user_id, email, role),
            )
        connection.exec_driver_sql(
            "INSERT INTO counselor_student_assignments (counselor_id, student_id, assigned_by) VALUES (1, 2, 3)"
        )

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO counselor_student_assignments (counselor_id, student_id, assigned_by) VALUES (1, 2, 3)"
            )

    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE counselor_student_assignments SET revoked_at='2026-11-22 00:00:00' WHERE counselor_id=1 AND student_id=2"
        )
        connection.exec_driver_sql(
            "UPDATE counselor_student_assignments SET revoked_at=NULL, assigned_by=3 WHERE counselor_id=1 AND student_id=2"
        )
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM counselor_student_assignments").scalar_one() == 1
        connection.exec_driver_sql("DELETE FROM users WHERE id=3")
        assert connection.exec_driver_sql(
            "SELECT assigned_by FROM counselor_student_assignments WHERE counselor_id=1 AND student_id=2"
        ).scalar_one() is None
        connection.exec_driver_sql("DELETE FROM users WHERE id=1")
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM counselor_student_assignments").scalar_one() == 0

    engine.dispose()
