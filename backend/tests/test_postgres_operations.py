"""Opt-in deployment checks. Only create and remove databases owned by this test."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.database import get_db
from backend.app.main import app


pytestmark = pytest.mark.skipif(
    os.environ.get("MINDFUL_DISPOSABLE_POSTGRES") != "1",
    reason="Requires an explicitly disposable local PostgreSQL instance and client tools",
)
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def disposable_databases():
    url = make_url(os.environ["DATABASE_URL"])
    if (url.drivername != "postgresql+psycopg" or url.host not in {"localhost", "127.0.0.1"}
            or url.database != "mindful_ops_test" or url.query):
        pytest.fail("PostgreSQL checks require the dedicated loopback mindful_ops_test database.")
    admin = psycopg.connect(
        host=url.host, port=url.port or 5432, dbname=url.database,
        user=url.username, password=url.password, autocommit=True,
    )
    created = []

    def create():
        name = "mindful_ops_" + uuid4().hex
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        created.append(name)
        return url.set(database=name)

    try:
        yield create
    finally:
        for name in reversed(created):
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.close()


def migrate(url, revision="head", *, succeeds=True):
    env = os.environ.copy()
    env.update(DATABASE_URL=url.render_as_string(hide_password=False), ENVIRONMENT="test")
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ROOT / "backend" / "alembic.ini"), "upgrade", revision],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    assert (result.returncode == 0) == succeeds, "Unexpected migration exit status"


def client_environment(url):
    return {
        **os.environ, "PGHOST": url.host, "PGPORT": str(url.port or 5432),
        "PGDATABASE": url.database, "PGUSER": url.username, "PGPASSWORD": url.password or "",
    }


def test_postgres_migration_readiness_and_backup_restore(disposable_databases, tmp_path):
    source = disposable_databases()
    restored = disposable_databases()
    engine = create_engine(source, pool_pre_ping=True, connect_args={"connect_timeout": 2})

    def isolated_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = isolated_db
    try:
        with TestClient(app) as client:
            assert client.get("/api/ready").status_code == 503
            migrate(source)
            assert client.get("/api/ready").status_code == 200
            # A failed connection must be reported as unavailable and recover on the next check.
            unavailable = create_engine(source.set(port=1), connect_args={"connect_timeout": 2})
            def unavailable_db():
                with Session(unavailable) as session:
                    yield session
            app.dependency_overrides[get_db] = unavailable_db
            try:
                response = client.get("/api/ready")
                assert response.status_code == 503
                assert response.json() == {"detail": "Service is not ready."}
            finally:
                unavailable.dispose()
                app.dependency_overrides[get_db] = isolated_db
            assert client.get("/api/ready").status_code == 200
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
                "VALUES ('synthetic-ops@example.invalid', 'test-hash', 'Synthetic', 'student', true, 0)"
            )
        dump = tmp_path / "synthetic.dump"
        for command, env in (
            (["pg_dump", "--format=custom", "--file", str(dump)], client_environment(source)),
            (["pg_restore", "--exit-on-error", "--no-owner", "--no-privileges", "--dbname", restored.database, str(dump)], client_environment(restored)),
        ):
            result = subprocess.run(command, env=env, capture_output=True)
            assert result.returncode == 0, "PostgreSQL backup or restore failed"
        restored_engine = create_engine(restored)
        try:
            with restored_engine.connect() as connection:
                assert connection.exec_driver_sql("SELECT count(*) FROM users WHERE email = 'synthetic-ops@example.invalid'").scalar_one() == 1
                assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0013_device_usage_idempotency"
        finally:
            restored_engine.dispose()
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_postgres_failed_upgrade_preserves_prior_revision(disposable_databases):
    url = disposable_databases()
    migrate(url, "0012_model_provenance_lineage")
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE device_usage_summaries ADD COLUMN idempotency_key VARCHAR(36)")
        migrate(url, succeeds=False)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0012_model_provenance_lineage"
            assert connection.exec_driver_sql("SELECT count(*) FROM device_usage_summaries").scalar_one() == 0
    finally:
        engine.dispose()


def test_postgres_upgrades_legacy_alembic_version_column(disposable_databases):
    url = disposable_databases()
    migrate(url, "0010_refresh_session_families")
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(32)")
        migrate(url)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0013_device_usage_idempotency"
    finally:
        engine.dispose()


def test_postgres_usage_idempotency_and_migration_preserve_records(disposable_databases):
    url = disposable_databases()
    migrate(url, "0012_model_provenance_lineage")
    engine = create_engine(url, pool_size=5)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO users (email, password_hash, full_name, role, is_active, failed_login_attempts) "
                "VALUES ('legacy-usage@example.invalid', 'test-hash', 'Synthetic', 'student', true, 0)"
            )
            connection.exec_driver_sql(
                "INSERT INTO device_usage_summaries (user_id, captured_at, total_minutes, social_minutes, app_breakdown, source) "
                "SELECT id, '2026-11-01 10:00:00+00', 10, 2, '{}', 'android_usage_stats' FROM users"
            )
        migrate(url)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT total_minutes, idempotency_key FROM device_usage_summaries").one() == (10, None)

        def isolated_db():
            with Session(engine, expire_on_commit=False) as session:
                yield session

        app.dependency_overrides[get_db] = isolated_db
        try:
            with TestClient(app) as client:
                headers = []
                for email in ("usage-a@example.com", "usage-b@example.com"):
                    response = client.post("/api/auth/register", json={
                        "email": email, "password": "synthetic-password-123", "full_name": "Synthetic",
                    })
                    assert response.status_code == 201
                    header = {"Authorization": "Bearer " + response.json()["access_token"]}
                    assert client.put("/api/consent", headers=header, json={"purposes": {
                        "wellbeing_assessments": False,
                        "device_usage": True,
                        "journal_lifestyle": False,
                        "cloud_companion": False,
                    }}).status_code == 200
                    headers.append(header)
                payload = {
                    "captured_at": "2026-11-01T10:00:00Z", "total_minutes": 10, "social_minutes": 2,
                    "app_breakdown": {}, "idempotency_key": str(uuid4()),
                }
                barrier = Barrier(2)
                def submit():
                    barrier.wait(timeout=10)
                    return client.post("/api/me/device-usage", headers=headers[0], json=payload)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda _: submit(), range(2)))
                assert [r.status_code for r in results] == [201, 201]
                assert results[0].json() == results[1].json()
                assert client.post("/api/me/device-usage", headers=headers[0], json={**payload, "total_minutes": 11}).status_code == 409
                other = client.post("/api/me/device-usage", headers=headers[1], json=payload)
                assert other.status_code == 201 and other.json() != results[0].json()
        finally:
            app.dependency_overrides.pop(get_db, None)
        env = os.environ.copy()
        env.update(DATABASE_URL=url.render_as_string(hide_password=False), ENVIRONMENT="test")
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(ROOT / "backend" / "alembic.ini"),
             "downgrade", "0012_model_provenance_lineage"],
            cwd=ROOT, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, "PostgreSQL downgrade failed"
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT count(*) FROM device_usage_summaries").scalar_one() == 3
            assert connection.exec_driver_sql("SELECT count(*) FROM device_usage_summaries WHERE total_minutes = 10").scalar_one() == 3
    finally:
        engine.dispose()
