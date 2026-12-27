from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    detail: str | None = None


class PredictionHistoryItem(BaseModel):
    id: int
    module: str
    model_name: str
    model_version: str
    predicted_label: str
    confidence: float | None = None
    input_summary: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class PredictionHistoryResponse(BaseModel):
    success: bool = True
    count: int
    items: list[PredictionHistoryItem]
