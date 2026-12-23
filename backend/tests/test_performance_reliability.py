from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import ConsentEvent, ConsentPurpose, RefreshToken, User
from backend.app.security import create_access_token


def test_summary_reads_latest_consent_once_and_respects_withdrawal():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(email="perf@example.invalid", full_name="Synthetic", password_hash="unused", role="student", is_active=True)
        db.add(user)
        db.flush()
        db.add(RefreshToken(user_id=user.id, family_id="test-family", token_hash="test-hash", expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
        for purpose in ConsentPurpose:
            db.add(ConsentEvent(user_id=user.id, purpose=purpose.value, is_granted=True, version="test"))
        db.add(ConsentEvent(user_id=user.id, purpose=ConsentPurpose.JOURNAL_LIFESTYLE.value, is_granted=False, version="test"))
        db.commit()
        token = create_access_token(str(user.id), "student", "test-family")

    def isolated_db():
        with Session(engine) as db:
            yield db

    consent_reads = []

    @event.listens_for(engine, "before_cursor_execute")
    def count_consent_reads(_conn, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith("SELECT") and "consent_events" in statement:
            consent_reads.append(statement)

    app.dependency_overrides[get_db] = isolated_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/me/summary", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json()["latest_prediction"] is None
        assert len(consent_reads) == 1
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_transient_database_failure_returns_safe_retry_response():
    def unavailable():
        raise OperationalError("private query", {}, Exception("private details"))

    app.dependency_overrides[get_db] = unavailable
    try:
        with TestClient(app) as client:
            response = client.get("/api/me/summary", headers={"Authorization": "Bearer synthetic"})
        assert response.status_code == 503
        assert response.headers["Retry-After"] == "5"
        assert "private" not in response.text
    finally:
        app.dependency_overrides.pop(get_db, None)
