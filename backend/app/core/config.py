from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve repository root so `.env` is found regardless of cwd
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AgriSense AI"
    app_env: str = "development"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"

    database_url: str = "sqlite:///./agrisense_dev.db"

    jwt_secret_key: str = "dev-only-change-before-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    weather_api_url: str = "https://api.open-meteo.com/v1/forecast"
    weather_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    weather_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    weather_timeout_seconds: float = 10.0
    weather_cache_ttl_seconds: int = 300
    weather_snapshot_retention_days: int = 30

    storage_dir: Path = ROOT_DIR / "storage"
    upload_dir: Path = ROOT_DIR / "storage" / "uploads"
    gradcam_dir: Path = ROOT_DIR / "storage" / "gradcam"
    model_dir: Path = ROOT_DIR / "storage" / "models"
    evaluation_dir: Path = ROOT_DIR / "evaluation"

    # Inference & upload safety settings
    max_upload_size_mb: int = 10
    disease_model_arch: str = "mobilenet_v3_small"

    # Security & production settings
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 60
    enable_api_docs: bool = True
    debug: bool = False

    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    def has_weak_jwt_secret(self) -> bool:
        sec = self.jwt_secret_key.strip().lower()
        return len(sec) < 24 or sec.startswith("change-me") or sec.startswith("dev-only")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
