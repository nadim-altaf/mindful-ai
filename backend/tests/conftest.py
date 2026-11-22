import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base, configure_sqlite_foreign_keys, get_db
from backend.app.main import app


@pytest.fixture
def client():
    app.state.limiter.reset()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    configure_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    test_client = TestClient(app)
    test_client.session_factory = session_factory
    with test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
