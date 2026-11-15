from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_app_initialization():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Loka ML Model API"


def test_health_check_returns_204():
    response = client.get("/health_check")

    assert response.status_code == 204
    assert response.content == b""
