from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.database.session import get_db
from backend.app.ml.model_loader import ModelRegistry, get_model_registry
from backend.app.schemas.disease import DiseaseExplainResponse, DiseasePredictResponse
from backend.app.services.disease_service import run_disease_prediction
from backend.app.services.gradcam_service import generate_gradcam_explanation
from backend.app.utils.image_validation import validate_image_upload

router = APIRouter(prefix="/disease", tags=["Disease Detection"])


@router.post(
    "/predict",
    response_model=DiseasePredictResponse,
    summary="Predict crop leaf disease from an uploaded JPEG/PNG image",
    dependencies=[Depends(enforce_rate_limit)],
)
async def predict_disease(
    file: UploadFile = File(..., description="Plant leaf image (JPEG or PNG)."),
    top_k: int = Query(default=3, ge=1, le=10),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_model_registry),
    db: Session = Depends(get_db),
) -> DiseasePredictResponse:
    """Validate uploaded image and run real CNN inference.

    Returns HTTP 503 if no trained PlantVillage checkpoint or PyTorch runtime is loaded.
    """
    validated = await validate_image_upload(file, max_size_bytes=settings.max_upload_size_bytes)
    return run_disease_prediction(image=validated, registry=registry, top_k=top_k, db=db)


@router.post(
    "/explain",
    response_model=DiseaseExplainResponse,
    summary="Generate Grad-CAM explanation overlay for a leaf image",
    dependencies=[Depends(enforce_rate_limit)],
)
async def explain_disease(
    file: UploadFile = File(..., description="Plant leaf image (JPEG or PNG)."),
    target_class_idx: int | None = Query(
        default=None,
        ge=0,
        description="Optional class index to explain; defaults to top predicted class.",
    ),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_model_registry),
) -> DiseaseExplainResponse:
    """Generate a genuine forward/backward Grad-CAM heatmap overlay as base64 PNG.

    Returns HTTP 503 if no trained PyTorch checkpoint is available. Never produces fake heatmaps.
    """
    validated = await validate_image_upload(file, max_size_bytes=settings.max_upload_size_bytes)
    return generate_gradcam_explanation(
        image=validated,
        registry=registry,
        target_class_idx=target_class_idx,
    )
