from fastapi import APIRouter, Depends

from backend.app.core.config import Settings, get_settings
from backend.app.database.session import check_database_connection
from backend.app.ml.model_loader import ModelRegistry, get_model_registry
from backend.app.schemas.health import HealthResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Backend and model readiness check")
def health_check(
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_model_registry),
) -> HealthResponse:
    """Return real API health, database connectivity, and dynamic model availability."""
    db_ok = check_database_connection()
    models_loaded = registry.models_loaded_flags()
    loaded_count = sum(1 for v in models_loaded.values() if v)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_connected=db_ok,
        models_loaded=models_loaded,
        message=f"Backend running. {loaded_count}/{len(models_loaded)} modules loaded.",
    )
