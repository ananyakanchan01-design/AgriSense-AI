"""Business logic for Crop Recommendation inference and persistence."""

from __future__ import annotations

import json
import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database.models import PredictionRecord
from backend.app.ml.model_loader import ModelRegistry
from backend.app.schemas.crop import (
    CropCandidate,
    CropPredictionDetail,
    CropRecommendRequest,
    CropRecommendResponse,
)

logger = logging.getLogger(__name__)


def run_crop_recommendation(
    payload: CropRecommendRequest,
    registry: ModelRegistry,
    db: Session | None = None,
) -> CropRecommendResponse:
    if not registry.crop_status.available or registry.crop_recommender is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Crop recommendation model is currently unavailable. "
                f"Reason: {registry.crop_status.error or 'artifact not loaded'}"
            ),
        )

    features = {
        "N": payload.N,
        "P": payload.P,
        "K": payload.K,
        "temperature": payload.temperature,
        "humidity": payload.humidity,
        "ph": payload.ph,
        "rainfall": payload.rainfall,
    }
    try:
        result = registry.crop_recommender.predict(features, top_k=payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during crop recommendation inference.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Crop recommendation inference failed.",
        ) from exc

    prediction_id: int | None = None
    if db is not None:
        try:
            record = PredictionRecord(
                module="crop_recommendation",
                model_name=str(result["model_name"]),
                model_version=str(result["model_version"]),
                predicted_label=str(result["recommended_crop"]),
                confidence=float(result["confidence"]),
                input_summary_json=json.dumps(features),
                metadata_json=json.dumps({"top_k": result["top_k"]}),
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            prediction_id = record.id
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to persist crop prediction record: %s", exc)

    detail = CropPredictionDetail(
        recommended_crop=result["recommended_crop"],
        confidence=result["confidence"],
        top_k=[CropCandidate(**c) for c in result["top_k"]],
        feature_order=result["feature_order"],
        model_name=result["model_name"],
        model_version=result["model_version"],
        inference_time_ms=result["inference_time_ms"],
    )
    return CropRecommendResponse(prediction=detail, prediction_id=prediction_id)
