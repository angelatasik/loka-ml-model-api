"""Tests for API-key authentication."""

import hashlib
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.auth import get_current_user_id
from app.models import APIKey


def test_missing_api_key() -> None:
    """Reject requests without an API key."""
    db = Mock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user_id(api_key=None, db=db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Missing API key"
    db.scalar.assert_not_called()


def test_invalid_api_key() -> None:
    """Reject API keys that do not exist."""
    db = Mock()
    db.scalar.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        get_current_user_id(api_key="invalid-key", db=db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid API key"


def test_valid_api_key() -> None:
    """Return the user ID associated with a valid API key."""
    db = Mock()
    db.scalar.return_value = APIKey(
        user_id="test-user-id",
        key_hash=hashlib.sha256(b"valid-key").hexdigest(),
        is_active=True,
    )

    user_id = get_current_user_id(api_key="valid-key", db=db)

    assert user_id == "test-user-id"


def test_api_key_is_hashed_before_lookup() -> None:
    """Ensure authentication queries the hashed key, not its raw value."""
    db = Mock()
    db.scalar.return_value = None

    with pytest.raises(HTTPException):
        get_current_user_id(api_key="secret-key", db=db)

    statement = db.scalar.call_args.args[0]
    compiled = statement.compile()

    assert hashlib.sha256(b"secret-key").hexdigest() in compiled.params.values()
    assert "secret-key" not in compiled.params.values()
