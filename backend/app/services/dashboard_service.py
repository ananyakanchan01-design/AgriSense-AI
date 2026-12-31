"""Fault-isolated aggregator service for `GET /api/v1/dashboard/summary`.

Calls existing backend services directly without duplicating business logic.
Every subsystem is wrapped cleanly so one unavailable service (e.g., missing
disease model, Open-Meteo timeout, or unbuilt RAG index) never breaks the
entire dashboard response.
"""

from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.database.models import PredictionRecord
from backend.app.ml.model_loader import ModelRegistry
from backend.app.schemas.common import PredictionHistoryItem
from backend.app.schemas.dashboard import (
    DashboardActivityPoint,
    DashboardAssistantSection,
    DashboardCountEntry,
    DashboardMetricsSnapshot,
    DashboardSummaryResponse,
    DashboardWeatherSection,
)
from backend.app.services.weather_service import get_weather_summary
from backend.rag.rag_service import RAGService

logger = logging.getLogger(__name__)


def _record_to_item(rec: PredictionRecord) -> PredictionHistoryItem:
    try:
        inp = json.loads(rec.input_summary_json)
    except Exception:
        inp = {}
    return PredictionHistoryItem(
        id=rec.id,
        module=rec.module,
        model_name=rec.model_name,
        model_version=rec.model_version,
        predicted_label=rec.predicted_label,
        confidence=rec.confidence,
        input_summary=inp,
        created_at=rec.created_at,
    )


def _safe_load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _build_metrics_snapshot(settings: Settings) -> DashboardMetricsSnapshot:
    eval_dir = Path(settings.evaluation_dir)
    crop_summary = _safe_load_json(eval_dir / "crop_metrics" / "crop_training_summary.json")
    disease_meta = _safe_load_json(
        eval_dir / "disease_metrics" / "mobilenet_v3_small_evaluation_metrics.json"
    )
    snap = DashboardMetricsSnapshot()
    if crop_summary:
        snap.crop_model_name = crop_summary.get("selected_model_name")
        test_block = crop_summary.get("selected_held_out_test") or {}
        if isinstance(test_block.get("f1_macro"), (int, float)):
            snap.crop_test_macro_f1 = float(test_block["f1_macro"])
    if disease_meta:
        snap.disease_model_name = disease_meta.get("arch")
        if isinstance(disease_meta.get("accuracy"), (int, float)):
            snap.disease_test_accuracy = float(disease_meta["accuracy"])
        if isinstance(disease_meta.get("f1_macro"), (int, float)):
            snap.disease_test_macro_f1 = float(disease_meta["f1_macro"])
    return snap


async def build_dashboard_summary(
    settings: Settings,
    registry: ModelRegistry,
    rag: RAGService,
    db: Session,
    latitude: float | None = None,
    longitude: float | None = None,
    history_limit: int = 100,
) -> DashboardSummaryResponse:
    # 1. Model registry status (never fails the dashboard)
    try:
        models_status = registry.status_summary()
        models_loaded = registry.models_loaded_flags()
    except Exception as exc:
        logger.warning("Dashboard model status check failed: %s", type(exc).__name__)
        models_status = {}
        models_loaded = {
            "disease_detection": False,
            "crop_recommendation": False,
            "weather_risk_rules": False,
            "rag_assistant": False,
        }

    # 2. Real persisted prediction history & aggregations
    records: list[PredictionRecord] = []
    try:
        stmt = select(PredictionRecord).order_by(PredictionRecord.created_at.desc()).limit(history_limit)
        records = list(db.execute(stmt).scalars().all())
    except Exception as exc:
        logger.warning("Dashboard prediction query failed: %s", type(exc).__name__)

    items = [_record_to_item(r) for r in records]
    latest_crop = next((i for i in items if i.module == "crop_recommendation"), None)
    latest_disease = next((i for i in items if i.module == "disease_detection"), None)

    crop_counts: Counter[str] = Counter()
    disease_counts: Counter[str] = Counter()
    daily_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"crop": 0, "disease": 0})

    for item in items:
        day_key = item.created_at.strftime("%Y-%m-%d")
        if item.module == "crop_recommendation":
            crop_counts[item.predicted_label] += 1
            daily_buckets[day_key]["crop"] += 1
        elif item.module == "disease_detection":
            disease_counts[item.predicted_label] += 1
            daily_buckets[day_key]["disease"] += 1

    crop_dist = [
        DashboardCountEntry(label=label, count=cnt)
        for label, cnt in crop_counts.most_common(10)
    ]
    disease_dist = [
        DashboardCountEntry(label=label, count=cnt)
        for label, cnt in disease_counts.most_common(10)
    ]
    activity_points = [
        DashboardActivityPoint(
            date=day,
            crop_count=counts["crop"],
            disease_count=counts["disease"],
            total=counts["crop"] + counts["disease"],
        )
        for day, counts in sorted(daily_buckets.items())
    ]

    # 3. Weather section (only fetches when real user-selected coordinates are passed)
    if latitude is None or longitude is None:
        weather_section = DashboardWeatherSection(
            available=False,
            status="location_not_selected",
            error="Select a location on the Weather page or Dashboard to load live Open-Meteo data.",
        )
    else:
        try:
            wx = await get_weather_summary(
                latitude=latitude,
                longitude=longitude,
                settings=settings,
                db=db,
            )
            weather_section = DashboardWeatherSection(
                available=True,
                status="ok",
                source=wx.source,
                attribution=wx.attribution,
                latitude=wx.latitude,
                longitude=wx.longitude,
                timezone=wx.timezone,
                retrieved_at=wx.retrieved_at,
                overall_severity=wx.overall_severity,
                rule_version=wx.rule_version,
                current=wx.current,
                daily=wx.daily,
                alerts=wx.risks,
            )
        except Exception as exc:
            logger.warning("Dashboard weather fetch unavailable: %s", type(exc).__name__)
            weather_section = DashboardWeatherSection(
                available=False,
                status="unavailable",
                latitude=latitude,
                longitude=longitude,
                error="Live weather data could not be loaded right now. Please retry.",
            )

    # 4. RAG assistant section (isolated)
    try:
        rag_h = rag.health_status()
        assistant_section = DashboardAssistantSection(
            available=bool(rag_h.get("ready")),
            generation_mode=str(rag_h.get("generation_mode", "extractive_retrieval")),
            llm_available=bool(rag_h.get("llm_available", False)),
            documents_indexed=int(rag_h.get("documents_indexed", 0)),
            chunks_indexed=int(rag_h.get("chunks_indexed", 0)),
            error=rag_h.get("error"),
        )
    except Exception as exc:
        logger.warning("Dashboard assistant health check failed: %s", type(exc).__name__)
        assistant_section = DashboardAssistantSection(
            available=False,
            error="Assistant status could not be checked.",
        )

    return DashboardSummaryResponse(
        generated_at=datetime.now(timezone.utc),
        models=models_status,
        models_loaded=models_loaded,
        metrics_snapshot=_build_metrics_snapshot(settings),
        total_predictions_in_window=len(items),
        latest_crop_prediction=latest_crop,
        latest_disease_prediction=latest_disease,
        crop_distribution=crop_dist,
        disease_distribution=disease_dist,
        activity_by_date=activity_points,
        recent_activity=items[:8],
        weather=weather_section,
        assistant=assistant_section,
    )
