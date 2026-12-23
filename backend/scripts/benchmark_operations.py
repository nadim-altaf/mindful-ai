"""Synthetic in-memory protected endpoint benchmark. No application database is used."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from statistics import median
from time import perf_counter

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import ConsentEvent, ConsentPurpose, RefreshToken, User
from backend.app.security import create_access_token


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=30)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(email="benchmark@example.invalid", full_name="Synthetic Benchmark", password_hash="unused", role="student", is_active=True)
        db.add(user)
        db.flush()
        db.add(RefreshToken(user_id=user.id, family_id="synthetic-session", token_hash="synthetic-hash", expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
        for purpose in ConsentPurpose:
            db.add(ConsentEvent(user_id=user.id, purpose=purpose.value, is_granted=True, version="benchmark"))
        db.commit()
        token = create_access_token(str(user.id), "student", "synthetic-session")

    def isolated_db():
        with Session(engine) as db:
            yield db

    count = 0

    @event.listens_for(engine, "before_cursor_execute")
    def count_queries(*_args):
        nonlocal count
        count += 1

    app.dependency_overrides[get_db] = isolated_db
    timings, queries = [], []
    try:
        with TestClient(app) as client:
            for index in range(args.iterations + 1):
                count = 0
                start = perf_counter()
                response = client.get("/api/me/summary", headers={"Authorization": f"Bearer {token}"})
                elapsed = (perf_counter() - start) * 1000
                if response.status_code != 200:
                    raise RuntimeError(f"Benchmark request failed with status {response.status_code}")
                if index:
                    timings.append(elapsed)
                    queries.append(count)
        print(json.dumps({"endpoint": "/api/me/summary", "iterations": args.iterations,
                          "median_ms": round(median(timings), 2), "queries_per_request": sorted(set(queries))}))
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


if __name__ == "__main__":
    main()
