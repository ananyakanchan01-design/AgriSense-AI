from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.database.session import check_database_connection
from backend.app.schemas.health import HealthResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Report real API, database, and ML model load status without fabricating data."""
    settings = get_settings()
    db_ok = check_database_connection()

    # Day 1: no trained models exist yet; report truthfully.
    models_loaded = {
        "disease_detection": False,
        "crop_recommendation": False,
        "weather_risk_rules": False,
        "rag_assistant": False,
    }

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_connected=db_ok,
        models_loaded=models_loaded,
        message="Day 1 backend skeleton running. No ML models are trained or loaded yet.",
    )
