"""Pydantic schemas for the unified Day 9 dashboard summary endpoint."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.app.schemas.common import PredictionHistoryItem
from backend.app.schemas.weather import (
    AgriculturalRiskAlert,
    CurrentWeatherData,
    DailyForecastItem,
    RiskSeverity,
)


class DashboardCountEntry(BaseModel):
    label: str
    count: int


class DashboardActivityPoint(BaseModel):
    date: str
    crop_count: int = 0
    disease_count: int = 0
    total: int = 0


class DashboardWeatherSection(BaseModel):
    available: bool
    status: str  # "ok" | "location_not_selected" | "unavailable"
    error: str | None = None
    source: str | None = None
    attribution: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    timezone: str | None = None
    retrieved_at: datetime | None = None
    overall_severity: RiskSeverity | None = None
    rule_version: str | None = None
    current: CurrentWeatherData | None = None
    daily: list[DailyForecastItem] = Field(default_factory=list)
    alerts: list[AgriculturalRiskAlert] = Field(default_factory=list)


class DashboardAssistantSection(BaseModel):
    available: bool
    generation_mode: str = "extractive_retrieval"
    llm_available: bool = False
    documents_indexed: int = 0
    chunks_indexed: int = 0
    error: str | None = None


class DashboardMetricsSnapshot(BaseModel):
    crop_test_macro_f1: float | None = None
    crop_model_name: str | None = None
    disease_test_accuracy: float | None = None
    disease_test_macro_f1: float | None = None
    disease_model_name: str | None = None


class DashboardSummaryResponse(BaseModel):
    success: bool = True
    generated_at: datetime
    auth_scoping: str = "not_implemented_dev_mode"
    auth_notice: str = (
        "Authentication and per-user data ownership are not implemented yet. "
        "Dashboard displays non-personal local development records and live service status."
    )
    models: dict[str, Any]
    models_loaded: dict[str, bool]
    metrics_snapshot: DashboardMetricsSnapshot
    total_predictions_in_window: int
    latest_crop_prediction: PredictionHistoryItem | None = None
    latest_disease_prediction: PredictionHistoryItem | None = None
    crop_distribution: list[DashboardCountEntry] = Field(default_factory=list)
    disease_distribution: list[DashboardCountEntry] = Field(default_factory=list)
    activity_by_date: list[DashboardActivityPoint] = Field(default_factory=list)
    recent_activity: list[PredictionHistoryItem] = Field(default_factory=list)
    weather: DashboardWeatherSection
    assistant: DashboardAssistantSection
