from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.database.session import get_db
from backend.app.ml.model_loader import ModelRegistry, get_model_registry
from backend.app.schemas.crop import CropRecommendRequest, CropRecommendResponse
from backend.app.services.crop_service import run_crop_recommendation

router = APIRouter(prefix="/crop", tags=["Crop Recommendation"])


@router.post(
    "/recommend",
    response_model=CropRecommendResponse,
    summary="Recommend suitable crops from soil and weather inputs",
    dependencies=[Depends(enforce_rate_limit)],
)
def recommend_crop(
    payload: CropRecommendRequest,
    registry: ModelRegistry = Depends(get_model_registry),
    db: Session = Depends(get_db),
) -> CropRecommendResponse:
    """Run real inference using the selected trained crop recommendation model.

    Enforces agronomic domain bounds via Pydantic and preserves exact training feature order.
    """
    return run_crop_recommendation(payload=payload, registry=registry, db=db)
