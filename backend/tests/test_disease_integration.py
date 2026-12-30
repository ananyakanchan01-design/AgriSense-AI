"""Day 7 tests for disease artifact contract, importer validation, and regressions."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from scripts.import_disease_artifacts import import_artifacts, validate_metadata_json


def _write_fake_bundle(bundle_dir: Path, class_count: int = 2, meta_num_classes: int = 2) -> None:
    """Create temporary unit-test fixture files strictly inside pytest `tmp_path`."""
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / "best_model.pt").write_bytes(b"unit-test-placeholder-bytes")
    labels = {f"cls_{i}": i for i in range(class_count)}
    (bundle_dir / "label_mapping.json").write_text(
        json.dumps({"label_to_id": labels, "id_to_label": {str(v): k for k, v in labels.items()}}),
        encoding="utf-8",
    )
    (bundle_dir / "training_config.json").write_text(
        json.dumps({"arch": "mobilenet_v3_small", "model_version": "disease_v1"}),
        encoding="utf-8",
    )
    (bundle_dir / "model_metadata.json").write_text(
        json.dumps(
            {
                "arch": "mobilenet_v3_small",
                "model_version": "disease_v1",
                "image_size": [224, 224],
                "normalize_mean": [0.485, 0.456, 0.406],
                "normalize_std": [0.229, 0.224, 0.225],
                "num_classes": meta_num_classes,
                "gradcam_target_layer": "features.12",
                "dataset_source": "unit-test-fixture",
                "evaluation_metrics": {"accuracy": 0.0},
            }
        ),
        encoding="utf-8",
    )
    (bundle_dir / "evaluation_metrics.json").write_text(json.dumps({"accuracy": 0.0}), encoding="utf-8")
    (bundle_dir / "classification_report.json").write_text(json.dumps({}), encoding="utf-8")


def test_import_disease_artifacts_valid_zip(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    _write_fake_bundle(bundle)
    zip_path = tmp_path / "agrisense_mobilenet_v3_small_artifacts.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for f in bundle.iterdir():
            zf.write(f, arcname=f.name)

    fake_repo = tmp_path / "repo"
    result = import_artifacts(zip_path, repo_root=fake_repo)
    assert result["arch"] == "mobilenet_v3_small"
    assert result["model_version"] == "disease_v1"
    assert (fake_repo / "storage" / "models" / "disease_detection" / "mobilenet_v3_small" / "best_model.pt").exists()
    assert (fake_repo / "storage" / "models" / "disease_detection" / "mobilenet_v3_small" / "model_metadata.json").exists()
    assert (fake_repo / "evaluation" / "disease_metrics" / "mobilenet_v3_small_evaluation_metrics.json").exists()


def test_import_disease_artifacts_rejects_class_mismatch(tmp_path: Path) -> None:
    bundle = tmp_path / "bad_bundle"
    _write_fake_bundle(bundle, class_count=2, meta_num_classes=5)
    with pytest.raises(ValueError, match="Class count mismatch"):
        validate_metadata_json(bundle)


def test_import_disease_artifacts_rejects_missing_file(tmp_path: Path) -> None:
    bundle = tmp_path / "incomplete"
    _write_fake_bundle(bundle)
    (bundle / "classification_report.json").unlink()
    with pytest.raises(FileNotFoundError, match="classification_report.json"):
        import_artifacts(bundle, repo_root=tmp_path / "repo")


def test_colab_notebook_valid_json_and_required_sections() -> None:
    nb_path = Path(__file__).resolve().parents[2] / "notebooks" / "AgriSense_Disease_Training.ipynb"
    assert nb_path.exists()
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    joined = "\n".join("".join(c.get("source", [])) for c in nb["cells"])
    for marker in ("mobilenet_v3_small", "best_model.pt", "model_metadata.json", "classification_report.json", "compute_gradcam", "plantvillage-dataset"):
        assert marker in joined


def test_existing_crop_and_status_remain_healthy() -> None:
    with TestClient(app) as client:
        status = client.get("/api/v1/models/status")
        crop = client.post(
            "/api/v1/crop/recommend",
            json={"N": 90, "P": 42, "K": 43, "temperature": 20.8, "humidity": 82, "ph": 6.5, "rainfall": 202.9},
        )
    assert status.status_code == 200
    assert status.json()["models"]["crop_recommendation"]["available"] is True
    assert isinstance(status.json()["models"]["disease_detection"]["available"], bool)
    assert crop.status_code == 200
    assert crop.json()["prediction"]["model_name"] == "random_forest"
