from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# --- Application initialization ---


def test_app_initialization():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Loka ML Model API"


# --- Health check endpoint ---


def test_health_check_returns_204():
    response = client.get("/health_check")

    assert response.status_code == 204
    assert response.content == b""


# --- Model inference endpoint ---


def test_call_model_returns_201():
    response = client.post("/call_model", json={"prompt": "Hello"})

    assert response.status_code == 201
    assert response.json() == {"response": "dummy response from prompt: Hello"}


def test_call_model_rejects_empty_prompt():
    response = client.post("/call_model", json={"prompt": ""})

    assert response.status_code == 422


def test_call_model_requires_prompt():
    response = client.post("/call_model", json={})

    assert response.status_code == 422


def test_call_model_uses_ml_model():
    with patch("app.main.super_chat_gpt_like_model") as mock_model:
        mock_model.return_value = "mocked response"

        response = client.post("/call_model", json={"prompt": "Hello"})

    mock_model.assert_called_once_with("Hello")
    assert response.status_code == 201
    assert response.json() == {"response": "mocked response"}
