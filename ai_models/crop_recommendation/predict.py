"""Inference wrapper for the trained Crop Recommendation model."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ai_models.crop_recommendation.preprocessing import CropPreprocessor

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = ROOT_DIR / "storage" / "models" / "crop_recommendation"
DEFAULT_PREP_DIR = ROOT_DIR / "storage" / "models" / "crop_preprocessing"


class CropRecommender:
    """Loads the selected trained model + preprocessing config for safe inference."""

    def __init__(
        self,
        model_dir: Path = DEFAULT_MODEL_DIR,
        prep_dir: Path = DEFAULT_PREP_DIR,
    ) -> None:
        self.model_dir = model_dir
        self.prep_dir = prep_dir
        self.model_path = model_dir / "best_model.joblib"
        self.metadata_path = model_dir / "model_metadata.json"

        for required in (self.model_path, self.metadata_path):
            if not required.exists():
                raise FileNotFoundError(
                    f"Missing Crop Recommendation artifact: {required}. "
                    "Run `ai_models/crop_recommendation/train.py` first."
                )

        self.metadata: dict[str, Any] = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        self.model = joblib.load(self.model_path)
        self.preprocessor = CropPreprocessor.load(prep_dir)
        self.feature_columns: list[str] = list(self.metadata["feature_columns"])
        self.class_names: list[str] = list(self.metadata["class_names"])

    def predict(self, features: dict[str, float], top_k: int = 3) -> dict[str, Any]:
        """Validate feature names/order and return top-k crop recommendations."""
        missing = [c for c in self.feature_columns if c not in features]
        if missing:
            raise ValueError(
                f"Missing required input features: {missing}. Expected order: {self.feature_columns}"
            )

        ordered_row = {col: float(features[col]) for col in self.feature_columns}
        frame = pd.DataFrame([ordered_row], columns=self.feature_columns)
        # Apply train-median imputation only; LogisticRegression pipeline owns its scaler.
        X_input = self.preprocessor.transform_inference(frame, scaled=False)

        t0 = time.perf_counter()
        if hasattr(self.model, "predict_proba"):
            probs = self.model.predict_proba(X_input)[0]
        else:
            pred_idx = int(self.model.predict(X_input)[0])
            probs = np.zeros(len(self.class_names), dtype=np.float64)
            probs[pred_idx] = 1.0
        latency_ms = (time.perf_counter() - t0) * 1000.0

        k = max(1, min(top_k, len(self.class_names)))
        top_indices = np.argsort(probs)[::-1][:k]
        recommendations = [
            {
                "crop": self.preprocessor.id_to_label[int(idx)],
                "confidence": round(float(probs[int(idx)]), 6),
            }
            for idx in top_indices
        ]

        return {
            "recommended_crop": recommendations[0]["crop"],
            "confidence": recommendations[0]["confidence"],
            "top_k": recommendations,
            "feature_order": self.feature_columns,
            "model_name": self.metadata["selected_model_name"],
            "model_version": self.metadata["model_version"],
            "inference_time_ms": round(float(latency_ms), 4),
        }
