"""Unit and integration verification tests for Day 3 models and configs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from ai_models.crop_recommendation.predict import CropRecommender
from ai_models.crop_recommendation.preprocessing import FEATURE_COLUMNS
from ai_models.disease_detection.predict import DiseasePredictor
from ai_models.disease_detection.train import (
    GRADCAM_TARGET_LAYERS,
    get_gradcam_target_layer,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
CROP_MODEL_DIR = ROOT_DIR / "storage" / "models" / "crop_recommendation"
CROP_PREP_DIR = ROOT_DIR / "storage" / "models" / "crop_preprocessing"


def test_crop_recommender_loads_and_predicts_real_model() -> None:
    if not (CROP_MODEL_DIR / "best_model.joblib").exists():
        pytest.skip("Crop recommendation model not trained yet.")

    recommender = CropRecommender(model_dir=CROP_MODEL_DIR, prep_dir=CROP_PREP_DIR)
    # Intentionally pass keys out of order to confirm ordering enforcement
    sample_unordered = {
        "rainfall": 202.9,
        "ph": 6.5,
        "humidity": 82.0,
        "temperature": 20.8,
        "K": 43.0,
        "P": 42.0,
        "N": 90.0,
    }
    result = recommender.predict(sample_unordered, top_k=3)

    assert result["feature_order"] == list(FEATURE_COLUMNS)
    assert result["recommended_crop"] in recommender.class_names
    assert len(result["top_k"]) == 3
    probs = [item["confidence"] for item in result["top_k"]]
    assert all(0.0 <= p <= 1.0 for p in probs)
    assert probs == sorted(probs, reverse=True)
    assert np.isfinite(result["inference_time_ms"])


def test_crop_recommender_rejects_missing_features() -> None:
    if not (CROP_MODEL_DIR / "best_model.joblib").exists():
        pytest.skip("Crop recommendation model not trained yet.")

    recommender = CropRecommender(model_dir=CROP_MODEL_DIR, prep_dir=CROP_PREP_DIR)
    with pytest.raises(ValueError, match="Missing required input features"):
        recommender.predict({"N": 90.0, "P": 42.0})


def test_disease_gradcam_layers_registered() -> None:
    for arch, layer in GRADCAM_TARGET_LAYERS.items():
        assert get_gradcam_target_layer(arch) == layer
    with pytest.raises(ValueError, match="No Grad-CAM target layer"):
        get_gradcam_target_layer("unknown_net")


def test_disease_predictor_honest_error_when_checkpoint_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Trained disease model artifact missing"):
        DiseasePredictor(arch="mobilenet_v3_small", model_dir=tmp_path)
