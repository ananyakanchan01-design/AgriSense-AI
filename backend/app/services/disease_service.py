"""Business logic for PlantVillage leaf disease inference.

Strictly honest: returns HTTP 503 if the real trained checkpoint or PyTorch
runtime is unavailable. Never produces mock predictions.
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database.models import PredictionRecord
from backend.app.ml.model_loader import ModelRegistry
from backend.app.schemas.disease import (
    DiseaseCandidate,
    DiseasePredictionDetail,
    DiseasePredictResponse,
)
from backend.app.utils.image_validation import ValidatedImageUpload

logger = logging.getLogger(__name__)


def run_disease_prediction(
    image: ValidatedImageUpload,
    registry: ModelRegistry,
    top_k: int = 3,
    db: Session | None = None,
) -> DiseasePredictResponse:
    if not registry.disease_status.available or registry.disease_predictor is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Disease detection model is not loaded. "
                "Train a real PlantVillage checkpoint (e.g., on Google Colab GPU) and install "
                "PyTorch/torchvision before calling this endpoint. "
                f"Status: {registry.disease_status.error or 'checkpoint missing'}"
            ),
        )

    suffix = ".png" if image.image_format == "PNG" else ".jpg"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(image.content)
            tmp_path = Path(tmp.name)

        raw = registry.disease_predictor.predict(tmp_path, top_k=top_k)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during disease detection inference.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Disease detection inference failed.",
        ) from exc
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    model_version = str(registry.disease_status.model_version or "disease_v1")
    prediction_id: int | None = None
    if db is not None:
        try:
            record = PredictionRecord(
                module="disease_detection",
                model_name=str(raw["arch"]),
                model_version=model_version,
                predicted_label=str(raw["predicted_class"]),
                confidence=float(raw["confidence"]),
                input_summary_json=json.dumps(
                    {
                        "filename": image.filename,
                        "format": image.image_format,
                        "size": [image.width, image.height],
                    }
                ),
                metadata_json=json.dumps({"top_k": raw["top_k"]}),
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            prediction_id = record.id
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to persist disease prediction record: %s", exc)

    detail = DiseasePredictionDetail(
        class_name=raw["predicted_class"],
        confidence=raw["confidence"],
        top_k=[DiseaseCandidate(**c) for c in raw["top_k"]],
        model_name=raw["arch"],
        model_version=model_version,
        gradcam_target_layer=raw.get("gradcam_target_layer"),
        inference_time_ms=raw.get("inference_time_ms"),
    )
    return DiseasePredictResponse(prediction=detail, prediction_id=prediction_id)
