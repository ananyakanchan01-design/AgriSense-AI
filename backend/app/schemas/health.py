from typing import Dict

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    database_connected: bool
    models_loaded: Dict[str, bool]
    message: str


class RootResponse(BaseModel):
    app_name: str
    version: str
    docs_url: str
    health_url: str
    api_v1_prefix: str
    note: str
