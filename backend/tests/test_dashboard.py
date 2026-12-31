"""Day 9 tests for the unified `/api/v1/dashboard/summary` endpoint and fault isolation."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import Settings
from backend.app.database.session import Base, get_db
from backend.app.main import app
from backend.app.ml.model_loader import ModelRegistry, get_model_registry
from backend.app.services.weather_service import clear_weather_cache
from backend.rag.rag_service import RAGService, get_rag_service


def test_01_dashboard_summary_real_modules_without_location() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["auth_scoping"] == "not_implemented_dev_mode"
    assert body["models_loaded"]["crop_recommendation"] is True
    assert body["models_loaded"]["weather_risk_rules"] is True
    assert body["weather"]["available"] is False
    assert body["weather"]["status"] == "location_not_selected"
    assert isinstance(body["crop_distribution"], list)
    assert isinstance(body["activity_by_date"], list)


def test_02_dashboard_partial_coordinates_rejected() -> None:
    with TestClient(app) as client:
        r1 = client.get("/api/v1/dashboard/summary?latitude=18.5")
        r2 = client.get("/api/v1/dashboard/summary?latitude=999&longitude=73.8")
    assert r1.status_code == 422
    assert r2.status_code == 422


def test_03_dashboard_empty_db_missing_models_and_rag_unavailable(tmp_path) -> None:
    empty_engine = create_engine(
        f"sqlite:///{tmp_path / 'empty.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=empty_engine)
    TestingSession = sessionmaker(bind=empty_engine, autoflush=False, autocommit=False)

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    broken_registry = ModelRegistry(settings=Settings(model_dir=tmp_path / "no_models"))
    broken_registry.load_all(force=True)
    empty_rag = RAGService(kb_dir=tmp_path / "no_kb", index_dir=tmp_path / "no_idx")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_model_registry] = lambda: broken_registry
    app.dependency_overrides[get_rag_service] = lambda: empty_rag
    try:
        with TestClient(app) as client:
            resp = client.get("/api/v1/dashboard/summary")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    body = resp.json()
    assert body["total_predictions_in_window"] == 0
    assert body["latest_crop_prediction"] is None
    assert body["latest_disease_prediction"] is None
    assert body["crop_distribution"] == []
    assert body["disease_distribution"] == []
    assert body["models_loaded"]["disease_detection"] is False
    assert body["models_loaded"]["crop_recommendation"] is False
    assert body["assistant"]["available"] is False


def test_04_dashboard_weather_failure_isolated(monkeypatch) -> None:
    clear_weather_cache()

    async def _timeout(*args, **kwargs):
        raise httpx.TimeoutException("simulated timeout")

    monkeypatch.setattr(httpx.AsyncClient, "get", _timeout)
    with TestClient(app) as client:
        resp = client.get("/api/v1/dashboard/summary?latitude=18.52&longitude=73.86")

    assert resp.status_code == 200
    body = resp.json()
    assert body["weather"]["available"] is False
    assert body["weather"]["status"] == "unavailable"
    assert body["models_loaded"]["crop_recommendation"] is True
