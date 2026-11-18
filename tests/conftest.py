"""Shared pytest fixtures for API tests."""

import hashlib
import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Configure the database before importing application modules.
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from app.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import APIKey, Base, User  # noqa: E402


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Create an isolated in-memory database for each test."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    session_factory = sessionmaker(bind=engine)

    try:
        with session_factory() as session:
            yield session
    finally:
        engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a test client with an isolated database session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def auth_headers(db_session: Session) -> dict[str, str]:
    """Create a test user and return their API-key header."""
    raw_key = "test-api-key"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

    user = User()
    db_session.add(user)
    db_session.flush()

    db_session.add(APIKey(user_id=user.id, key_hash=key_hash))
    db_session.commit()

    return {"X-API-Key": raw_key}
