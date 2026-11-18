"""Tests for application endpoints and model-call persistence."""

from unittest.mock import patch

from sqlalchemy import select

from app.models import ModelCall, User

# --- Application initialization ---


def test_app_initialization(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Loka ML Model API"


# --- Health check endpoint ---


def test_health_check_returns_204(client):
    response = client.get("/health_check")

    assert response.status_code == 204
    assert response.content == b""


# --- Model inference endpoint ---


def test_call_model_returns_201(client, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": "Hello"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.json() == {"response": "dummy response from prompt: Hello"}


def test_call_model_rejects_empty_prompt(client, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_call_model_rejects_whitespace_only_prompt(client, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": "   "},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_call_model_requires_prompt(client, auth_headers):
    response = client.post(
        "/call_model",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_call_model_uses_ml_model(client, auth_headers):
    with patch("app.inference.super_chat_gpt_like_model") as mock_model:
        mock_model.return_value = "mocked response"

        response = client.post(
            "/call_model",
            json={"prompt": "Hello"},
            headers=auth_headers,
        )

    mock_model.assert_called_once_with("Hello")
    assert response.status_code == 201
    assert response.json() == {"response": "mocked response"}


# --- Authentication ---


def test_call_model_requires_api_key(client):
    response = client.post(
        "/call_model",
        json={"prompt": "Hello"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing API key"


def test_call_model_rejects_invalid_api_key(client):
    response = client.post(
        "/call_model",
        json={"prompt": "Hello"},
        headers={"X-API-Key": "invalid-key"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid API key"


# --- Database persistence ---


def test_call_model_saves_record(client, db_session, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": "Database test"},
        headers=auth_headers,
    )

    assert response.status_code == 201

    model_call = db_session.scalar(select(ModelCall))

    assert model_call is not None
    assert model_call.status == "completed"
    assert model_call.prompt == "Database test"
    assert model_call.response == "dummy response from prompt: Database test"
    assert model_call.timestamp is not None
    assert model_call.duration >= 0

    user = db_session.scalar(select(User))
    assert user is not None
    assert model_call.user_id == user.id


def test_failed_call_is_recorded_and_consumes_one_slot(
    client, db_session, auth_headers
):
    with patch(
        "app.inference.super_chat_gpt_like_model",
        side_effect=RuntimeError("Simulated model failure"),
    ) as mock_model:
        response = client.post(
            "/call_model",
            json={"prompt": "Failing prompt"},
            headers=auth_headers,
        )

    mock_model.assert_called_once_with("Failing prompt")
    assert response.status_code == 500
    assert response.json() == {"detail": "Model execution failed"}

    db_session.expire_all()
    user = db_session.scalars(select(User)).one()
    model_call = db_session.scalars(select(ModelCall)).one()

    assert user.calls_used == 1
    assert model_call.user_id == user.id
    assert model_call.prompt == "Failing prompt"
    assert model_call.status == "failed"
    assert model_call.response is None
    assert model_call.timestamp is not None
    assert model_call.duration >= 0


def test_invalid_request_does_not_save_record(client, db_session, auth_headers):
    response = client.post(
        "/call_model",
        json={"prompt": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert db_session.scalar(select(ModelCall)) is None


def test_unauthorized_request_does_not_save_record(client, db_session):
    response = client.post(
        "/call_model",
        json={"prompt": "Hello"},
    )

    assert response.status_code == 401
    assert db_session.scalar(select(ModelCall)) is None
