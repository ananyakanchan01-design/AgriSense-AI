"""Safe singleton model loader for AgriSense AI FastAPI backend.

Loads real trained artifacts once during application startup. Never substitutes
mock or fallback predictions when an artifact or runtime library is missing.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass
class ModelEntryStatus:
    available: bool
    model_name: str | None = None
    model_version: str | None = None
    artifact_path: str | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "available": self.available,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "artifact_path": self.artifact_path,
            "error": self.error,
        }
        if self.extra:
            payload.update(self.extra)
        return payload


class ModelRegistry:
    """Thread-safe container holding loaded ML models and truthful load status."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = threading.Lock()
        self.crop_recommender: Any | None = None
        self.disease_predictor: Any | None = None
        self.crop_status = ModelEntryStatus(available=False, error="Not loaded yet.")
        self.disease_status = ModelEntryStatus(available=False, error="Not loaded yet.")
        self._initialized = False

    def load_all(self, force: bool = False) -> None:
        with self._lock:
            if self._initialized and not force:
                return
            self._load_crop_model()
            self._load_disease_model()
            self._initialized = True

    def _load_crop_model(self) -> None:
        crop_model_dir = Path(self.settings.model_dir) / "crop_recommendation"
        crop_prep_dir = Path(self.settings.model_dir) / "crop_preprocessing"
        artifact_path = crop_model_dir / "best_model.joblib"
        try:
            from ai_models.crop_recommendation.predict import CropRecommender

            recommender = CropRecommender(model_dir=crop_model_dir, prep_dir=crop_prep_dir)
            self.crop_recommender = recommender
            self.crop_status = ModelEntryStatus(
                available=True,
                model_name=recommender.metadata.get("selected_model_name"),
                model_version=recommender.metadata.get("model_version"),
                artifact_path=str(artifact_path),
                error=None,
                extra={
                    "num_classes": len(recommender.class_names),
                    "feature_order": recommender.feature_columns,
                },
            )
            logger.info(
                "Loaded crop model: %s (%s) with %d classes.",
                self.crop_status.model_name,
                self.crop_status.model_version,
                len(recommender.class_names),
            )
        except Exception as exc:
            self.crop_recommender = None
            self.crop_status = ModelEntryStatus(
                available=False,
                artifact_path=str(artifact_path),
                error=f"{type(exc).__name__}: {exc}",
            )
            logger.warning("Crop model unavailable: %s", self.crop_status.error)

    def _load_disease_model(self) -> None:
        disease_root = Path(self.settings.model_dir) / "disease_detection"
        arch = self.settings.disease_model_arch
        ckpt_path = disease_root / arch / "best_model.pt"
        try:
            from ai_models.disease_detection.predict import DiseasePredictor

            predictor = DiseasePredictor(arch=arch, model_dir=disease_root, device="auto")
            self.disease_predictor = predictor
            self.disease_status = ModelEntryStatus(
                available=True,
                model_name=predictor.arch,
                model_version=str(getattr(predictor, "model_version", None) or predictor.config.get("trained_at_utc", "disease_v1")),
                artifact_path=str(ckpt_path),
                error=None,
                extra={
                    "num_classes": len(predictor.id_to_label),
                    "gradcam_target_layer": predictor.gradcam_target_layer,
                    "device": str(predictor.device),
                },
            )
            logger.info(
                "Loaded disease model: %s (target_layer=%s, device=%s).",
                self.disease_status.model_name,
                predictor.gradcam_target_layer,
                predictor.device,
            )
        except Exception as exc:
            self.disease_predictor = None
            self.disease_status = ModelEntryStatus(
                available=False,
                model_name=arch,
                artifact_path=str(ckpt_path),
                error=f"{type(exc).__name__}: {exc}",
            )
            logger.warning("Disease model unavailable: %s", self.disease_status.error)

    def status_summary(self) -> dict[str, Any]:
        return {
            "crop_recommendation": self.crop_status.to_dict(),
            "disease_detection": self.disease_status.to_dict(),
        }

    def models_loaded_flags(self) -> dict[str, bool]:
        rag_ready = False
        try:
            from backend.rag.rag_service import get_rag_service

            rag_ready = get_rag_service().is_ready
        except Exception:
            rag_ready = False
        return {
            "disease_detection": self.disease_status.available,
            "crop_recommendation": self.crop_status.available,
            "weather_risk_rules": True,
            "rag_assistant": rag_ready,
        }


_registry = ModelRegistry()


def get_model_registry() -> ModelRegistry:
    return _registry
