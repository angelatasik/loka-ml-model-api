"""Tests for database-backed API-key authentication."""

import hashlib

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import get_current_user_id
from app.models import APIKey, Base, User


def test_inactive_api_key_is_rejected() -> None:
    """Ensure inactive API keys cannot authenticate users."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    raw_key = "inactive-test-key"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

    with Session(engine) as db:
        user = User()
        db.add(user)
        db.flush()

        db.add(
            APIKey(
                user_id=user.id,
                key_hash=key_hash,
                is_active=False,
            )
        )
        db.commit()

        try:
            get_current_user_id(api_key=raw_key, db=db)
        except HTTPException as exc:
            assert exc.status_code == 401
            assert exc.detail == "Invalid API key"
        else:
            raise AssertionError("Inactive API key was accepted")

    engine.dispose()
