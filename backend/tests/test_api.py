"""Day 4 comprehensive FastAPI backend, integration, validation, and Grad-CAM tests.

Tests clearly separate:
- REAL model integration tests (using the actual trained Random Forest crop model)
- Honest unavailable-model tests (disease checkpoint & PyTorch absent locally -> 503)
- Isolated unit tests (Grad-CAM math/overlay and simulated load failure)
"""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.ml.model_loader import ModelRegistry
from backend.app.services.gradcam_service import normalize_cam, overlay_heatmap_on_rgb


def _make_png_bytes(width: int = 64, height: int = 64, color=(40, 140, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_jpeg_bytes(width: int = 64, height: int = 64, color=(60, 120, 45)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="JPEG")
    return buf.getvalue()


def test_01_health_endpoint_reports_dynamic_models() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["models_loaded"]["crop_recommendation"] is True
    assert data["models_loaded"]["weather_risk_rules"] is True
    assert isinstance(data["models_loaded"]["disease_detection"], bool)


def test_02_models_status_and_metrics_endpoints() -> None:
    with TestClient(app) as client:
        status_resp = client.get("/api/v1/models/status")
        metrics_resp = client.get("/api/v1/models/metrics")

    assert status_resp.status_code == 200
    models = status_resp.json()["models"]
    assert models["crop_recommendation"]["available"] is True
    assert models["crop_recommendation"]["model_name"] == "random_forest"
    assert models["crop_recommendation"]["model_version"] == "crop_rec_v1"
    disease_entry = models["disease_detection"]
    if disease_entry["available"]:
        assert disease_entry["model_name"] == "mobilenet_v3_small"
        assert disease_entry["num_classes"] == 38
    else:
        assert disease_entry["error"] is not None

    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert metrics["crop_recommendation"]["available"] is True
    assert metrics["crop_recommendation"]["summary"]["selected_model_name"] == "random_forest"
    assert metrics["disease_detection"]["available"] is bool(disease_entry["available"])


def test_03_valid_disease_image_upload_real_or_honest_503() -> None:
    sample_leaf = Path("evaluation/gradcam_examples/gradcam_3_Tomato___Bacterial_spot.png")
    if sample_leaf.exists():
        im = Image.open(sample_leaf).convert("RGB")
        w, h = im.size
        buf = io.BytesIO()
        im.crop((0, int(h * 0.08), int(w * 0.5), h)).save(buf, format="PNG")
        img_bytes, fname, mime = buf.getvalue(), "leaf.png", "image/png"
    else:
        img_bytes, fname, mime = _make_jpeg_bytes(), "leaf.jpg", "image/jpeg"

    with TestClient(app) as client:
        status_info = client.get("/api/v1/models/status").json()["models"]["disease_detection"]
        resp = client.post(
            "/api/v1/disease/predict",
            files={"file": (fname, img_bytes, mime)},
        )

    if status_info["available"]:
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        pred = body["prediction"]
        assert pred["model_name"] == "mobilenet_v3_small"
        assert pred["model_version"] == "disease_v1"
        assert 0.0 <= pred["confidence"] <= 1.0
        assert len(pred["top_k"]) >= 1
    else:
        assert resp.status_code == 503
        assert "not loaded" in resp.json()["detail"].lower()


def test_04_invalid_corrupted_image_upload_rejected() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/disease/predict",
            files={"file": ("broken.jpg", b"not-real-image-bytes", "image/jpeg")},
        )
    assert resp.status_code == 400
    assert "invalid or corrupted" in resp.json()["detail"].lower()


def test_05_unsupported_image_format_rejected() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/disease/predict",
            files={"file": ("note.txt", b"hello world", "text/plain")},
        )
    assert resp.status_code == 415
    assert "unsupported image content type" in resp.json()["detail"].lower()


def test_05b_empty_image_rejected() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/disease/predict",
            files={"file": ("empty.png", b"", "image/png")},
        )
    assert resp.status_code == 400


def test_06_crop_recommendation_real_model_and_history_persistence() -> None:
    payload = {
        "N": 90.0,
        "P": 42.0,
        "K": 43.0,
        "temperature": 20.8,
        "humidity": 82.0,
        "ph": 6.5,
        "rainfall": 202.9,
        "top_k": 3,
    }
    with TestClient(app) as client:
        resp = client.post("/api/v1/crop/recommend", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        pred = data["prediction"]
        assert pred["model_name"] == "random_forest"
        assert pred["model_version"] == "crop_rec_v1"
        assert len(pred["top_k"]) == 3
        assert 0.0 <= pred["confidence"] <= 1.0
        assert pred["feature_order"] == ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
        assert "disclaimer" in data

        # Verify real persistence in /api/v1/predictions/history
        hist_resp = client.get("/api/v1/predictions/history?module=crop_recommendation&limit=5")
        assert hist_resp.status_code == 200
        hist = hist_resp.json()
        assert hist["count"] >= 1
        assert any(item["id"] == data["prediction_id"] for item in hist["items"])


def test_07_invalid_crop_inputs_rejected() -> None:
    bad_payload = {
        "N": -5.0,  # invalid negative nitrogen
        "P": 42.0,
        "K": 43.0,
        "temperature": 25.0,
        "humidity": 120.0,  # invalid >100% humidity
        "ph": 16.0,  # invalid >14 pH
        "rainfall": 100.0,
    }
    with TestClient(app) as client:
        resp = client.post("/api/v1/crop/recommend", json=bad_payload)
    assert resp.status_code == 422


def test_08_model_loading_failure_handled_truthfully(tmp_path: Path) -> None:
    broken_settings = Settings(model_dir=tmp_path)
    broken_registry = ModelRegistry(settings=broken_settings)
    broken_registry.load_all(force=True)

    assert broken_registry.crop_status.available is False
    assert broken_registry.crop_status.error is not None
    assert broken_registry.disease_status.available is False
    assert broken_registry.disease_status.error is not None


def test_09_gradcam_unit_math_and_overlay_and_endpoint_503() -> None:
    # Unit test: constant zero map stays zero safely (no NaN/Inf)
    flat = np.zeros((7, 7), dtype=np.float32)
    norm_flat = normalize_cam(flat)
    assert norm_flat.shape == (7, 7)
    assert np.all(norm_flat == 0.0)
    assert np.isfinite(norm_flat).all()

    # Unit test: non-constant map normalizes cleanly into [0, 1] and overlays preserving dimensions
    cam = np.linspace(-2.0, 5.0, 49, dtype=np.float32).reshape(7, 7)
    norm = normalize_cam(cam)
    assert pytest.approx(float(norm.min()), abs=1e-5) == 0.0
    assert pytest.approx(float(norm.max()), abs=1e-5) == 1.0

    orig = Image.open(io.BytesIO(_make_png_bytes(width=120, height=90)))
    overlay_bytes = overlay_heatmap_on_rgb(orig, norm, alpha=0.45)
    with Image.open(io.BytesIO(overlay_bytes)) as out_img:
        assert out_img.format == "PNG"
        assert out_img.size == (120, 90)

    # Endpoint test: real Grad-CAM when loaded, truthful 503 when absent
    with TestClient(app) as client:
        available = client.get("/api/v1/models/status").json()["models"]["disease_detection"]["available"]
        resp = client.post(
            "/api/v1/disease/explain",
            files={"file": ("leaf.png", _make_png_bytes(), "image/png")},
        )
    if available:
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["target_layer"] == "features.12"
        assert len(body["heatmap_image_base64"]) > 100
        # Also confirm invalid target_class_idx returns 400 (not 500)
        with TestClient(app) as client:
            bad = client.post(
                "/api/v1/disease/explain?target_class_idx=999",
                files={"file": ("leaf.png", _make_png_bytes(), "image/png")},
            )
        assert bad.status_code == 400
    else:
        assert resp.status_code == 503
        assert "grad-cam" in resp.json()["detail"].lower()


def test_10_swagger_docs_and_openapi_available() -> None:
    with TestClient(app) as client:
        docs_resp = client.get("/docs")
        schema_resp = client.get("/openapi.json")
    assert docs_resp.status_code == 200
    assert schema_resp.status_code == 200
    paths = schema_resp.json()["paths"]
    for expected in (
        "/api/v1/health",
        "/api/v1/models/status",
        "/api/v1/models/metrics",
        "/api/v1/crop/recommend",
        "/api/v1/disease/predict",
        "/api/v1/disease/explain",
        "/api/v1/predictions/history",
    ):
        assert expected in paths
