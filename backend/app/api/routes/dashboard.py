from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.database.session import get_db
from backend.app.ml.model_loader import ModelRegistry, get_model_registry
from backend.app.schemas.dashboard import DashboardSummaryResponse
from backend.app.services.dashboard_service import build_dashboard_summary
from backend.rag.rag_service import RAGService, get_rag_service

router = APIRouter(prefix="/dashboard", tags=["Unified Dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Unified real-time summary across all AgriSense AI modules",
)
async def dashboard_summary(
    latitude: float | None = Query(default=None, ge=-90.0, le=90.0),
    longitude: float | None = Query(default=None, ge=-180.0, le=180.0),
    history_limit: int = Query(default=100, ge=1, le=500),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_model_registry),
    rag: RAGService = Depends(get_rag_service),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    """Aggregate real statuses, predictions, metrics, weather, and RAG metadata.

    Individual module errors are isolated cleanly so a degraded service never fails
    the entire dashboard response. Note: authentication is not implemented yet.
    """
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide both latitude and longitude together, or omit both.",
        )

    return await build_dashboard_summary(
        settings=settings,
        registry=registry,
        rag=rag,
        db=db,
        latitude=latitude,
        longitude=longitude,
        history_limit=history_limit,
    )
