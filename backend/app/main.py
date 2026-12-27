from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import get_settings
from backend.app.routes.health import router as health_router
from backend.app.schemas.health import RootResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Ensure runtime storage directories exist on startup.
    for path in (settings.storage_dir, settings.upload_dir, settings.gradcam_dir, settings.model_dir):
        path.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Multimodal Smart Agriculture & Crop Intelligence Platform API. "
        "Day 1 skeleton: real health & configuration endpoints only. "
        "ML models, authentication, weather risk, and RAG endpoints will be added in upcoming milestones."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount health at both /health (Prompt 1 spec) and /api/v1/health
app.include_router(health_router)
app.include_router(health_router, prefix=settings.api_v1_prefix)


@app.get("/", response_model=RootResponse, tags=["System"])
def root() -> RootResponse:
    return RootResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        health_url="/health",
        api_v1_prefix=settings.api_v1_prefix,
        note="Experimental decision-support platform (Day 1 setup). No models trained yet.",
    )
