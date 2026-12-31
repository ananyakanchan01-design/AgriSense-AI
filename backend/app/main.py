"""FastAPI application entry point for AgriSense AI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes import assistant, crop, dashboard, disease, health, models, predictions, weather
from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging
from backend.app.database import models as db_models  # noqa: F401
from backend.app.database.session import Base, engine
from backend.app.ml.model_loader import get_model_registry
from backend.app.schemas.health import RootResponse
from backend.rag.rag_service import get_rag_service

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Ensure runtime storage directories exist
    for path in (settings.storage_dir, settings.upload_dir, settings.gradcam_dir, settings.model_dir):
        path.mkdir(parents=True, exist_ok=True)

    if settings.is_production():
        if settings.debug:
            logger.warning("DEBUG is enabled while APP_ENV=production; disable DEBUG in production.")
        if settings.has_weak_jwt_secret():
            logger.warning(
                "Weak/default JWT_SECRET_KEY detected in production configuration. "
                "Set a strong random secret before enabling authentication."
            )

    # Create ORM tables cleanly if they do not exist yet (dev SQLite / initial Postgres)
    Base.metadata.create_all(bind=engine)

    # Load real ML models ONCE at startup (safe singleton; never mocks missing artifacts)
    registry = get_model_registry()
    registry.load_all(force=True)
    # Load local FAISS RAG index if built
    rag_service = get_rag_service()
    rag_service.load_index()
    logger.info("Startup complete. Models loaded: %s", registry.models_loaded_flags())
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug and not settings.is_production(),
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url="/redoc" if settings.enable_api_docs else None,
    description=(
        "Multimodal Smart Agriculture & Crop Intelligence Platform API.\n\n"
        "- **Crop Recommendation**: Real trained Random Forest model (`crop_rec_v1`) with persisted prediction history.\n"
        "- **Disease Detection & Grad-CAM**: Real PyTorch CNN inference & forward/backward Grad-CAM hooks.\n"
        "- **Weather Intelligence**: Live Open-Meteo integration & transparent `weather_rules_v1` risk engine.\n"
        "- **AI Assistant (RAG)**: Local FAISS + `all-MiniLM-L6-v2` extractive retrieval over verified extension documents.\n"
        "- **Unified Dashboard**: Fault-isolated summary across all modules."
    ),
    lifespan=lifespan,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=()")
    if request.url.path.startswith(settings.api_v1_prefix):
        response.headers.setdefault("Cache-Control", "no-store")
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    """Log internally without exposing stack traces or secrets to API clients."""
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "internal_server_error", "detail": "An unexpected server error occurred."},
    )


# Backwards-compatible unprefixed /health alias for Day 1 frontend & tests
app.include_router(health.router)

# Versioned v1 API routes
api_v1 = settings.api_v1_prefix
app.include_router(health.router, prefix=api_v1)
app.include_router(models.router, prefix=api_v1)
app.include_router(crop.router, prefix=api_v1)
app.include_router(disease.router, prefix=api_v1)
app.include_router(predictions.router, prefix=api_v1)
app.include_router(weather.router, prefix=api_v1)
app.include_router(assistant.router, prefix=api_v1)
app.include_router(dashboard.router, prefix=api_v1)


@app.get("/", response_model=RootResponse, tags=["System"], summary="API root metadata")
def root() -> RootResponse:
    return RootResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.enable_api_docs else "disabled",
        health_url=f"{api_v1}/health",
        api_v1_prefix=api_v1,
        note="Experimental decision-support platform. Predictions require field verification.",
    )
