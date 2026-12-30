from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["app_name"] == "AgriSense AI"
    assert data["health_url"] == "/api/v1/health"
    assert data["docs_url"] == "/docs"


def test_health_endpoint_truthful_status() -> None:
    with TestClient(app) as tc:
        response = tc.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["models_loaded"]["crop_recommendation"] is True
    assert data["models_loaded"]["weather_risk_rules"] is True
    assert isinstance(data["models_loaded"]["disease_detection"], bool)


def test_health_v1_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["app_name"] == "AgriSense AI"
