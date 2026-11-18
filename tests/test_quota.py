"""Tests for the per-user ML model call limit."""

from hashlib import sha256
from unittest.mock import patch

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.models import APIKey, User


def test_user_can_make_three_model_calls(client, db_session, auth_headers):
    for _ in range(3):
        response = client.post(
            "/call_model",
            json={"prompt": "Hello"},
            headers=auth_headers,
        )
        assert response.status_code == 201

    user = db_session.query(User).first()
    db_session.refresh(user)

    assert user.calls_used == 3


def test_fourth_model_call_is_rejected(client, db_session, auth_headers):
    for _ in range(3):
        client.post(
            "/call_model",
            json={"prompt": "Hello"},
            headers=auth_headers,
        )

    with patch("app.inference.super_chat_gpt_like_model") as mock_model:
        response = client.post(
            "/call_model",
            json={"prompt": "Fourth call"},
            headers=auth_headers,
        )

    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Model call limit exceeded. Maximum 3 calls per user."
    )
    mock_model.assert_not_called()

    user = db_session.query(User).first()
    db_session.refresh(user)

    assert user.calls_used == 3


def test_sync_and_async_calls_share_limit(
    client, db_session, auth_headers, monkeypatch
):
    from app import main

    # Prevent the background task from running during this test.
    monkeypatch.setattr(
        main,
        "execute_model_job",
        lambda job_id: None,
    )

    for _ in range(2):
        response = client.post(
            "/call_model",
            json={"prompt": "Sync call"},
            headers=auth_headers,
        )
        assert response.status_code == 201

    response = client.post(
        "/async_call_model",
        json={"prompt": "Async call"},
        headers=auth_headers,
    )
    assert response.status_code == 200

    response = client.post(
        "/call_model",
        json={"prompt": "Fourth call"},
        headers=auth_headers,
    )
    assert response.status_code == 429

    user = db_session.query(User).first()
    db_session.refresh(user)

    assert user.calls_used == 3


def test_invalid_request_does_not_consume_quota(client, db_session, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422

    user = db_session.query(User).first()
    db_session.refresh(user)

    assert user.calls_used == 0


def test_each_user_has_independent_quota(client, db_session, auth_headers):
    # User A consumes all three calls.
    for _ in range(3):
        response = client.post(
            "/call_model",
            json={"prompt": "User A"},
            headers=auth_headers,
        )
        assert response.status_code == 201

    # Create User B with a separate API key.
    second_user = User()
    db_session.add(second_user)
    db_session.flush()

    second_api_key = "second-user-test-key"

    db_session.add(
        APIKey(
            user_id=second_user.id,
            key_hash=sha256(second_api_key.encode()).hexdigest(),
            is_active=True,
        )
    )
    db_session.commit()

    # User B should still have all three calls.
    response = client.post(
        "/call_model",
        json={"prompt": "User B"},
        headers={"X-API-Key": second_api_key},
    )

    assert response.status_code == 201

    db_session.refresh(second_user)
    assert second_user.calls_used == 1

    # User A must still be blocked.
    response = client.post(
        "/call_model",
        json={"prompt": "User A again"},
        headers=auth_headers,
    )

    assert response.status_code == 429


def test_failed_async_job_creation_does_not_consume_quota(
    client, db_session, auth_headers, monkeypatch
):

    original_commit = db_session.commit

    def failing_commit():
        raise SQLAlchemyError("Simulated database failure")

    monkeypatch.setattr(db_session, "commit", failing_commit)

    with pytest.raises(SQLAlchemyError):
        client.post(
            "/async_call_model",
            json={"prompt": "Hello"},
            headers=auth_headers,
        )

    monkeypatch.setattr(db_session, "commit", original_commit)

    db_session.rollback()

    user = db_session.query(User).first()
    assert user.calls_used == 0
