"""Tests for database-backed API-key authentication."""

import hashlib

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.models import APIKey, User


def test_inactive_api_key_is_rejected(db_session: Session) -> None:
    """Ensure inactive API keys cannot authenticate users."""
    raw_key = "inactive-test-key"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

    user = User()
    db_session.add(user)
    db_session.flush()

    db_session.add(
        APIKey(
            user_id=user.id,
            key_hash=key_hash,
            is_active=False,
        )
    )
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user_id(api_key=raw_key, db=db_session)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid API key"
