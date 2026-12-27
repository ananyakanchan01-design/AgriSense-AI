import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from backend.app.core.config import Settings, get_settings
from backend.app.ml.model_loader import ModelRegistry, get_model_registry

router = APIRouter(prefix="/models", tags=["Models & Evaluation"])


def _safe_load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


@router.get("/status", summary="Inspect real availability, versions, and load errors for ML models")
def models_status(registry: ModelRegistry = Depends(get_model_registry)) -> dict[str, Any]:
    """Never reports a model as available unless its real artifact loaded cleanly."""
    return {
        "success": True,
        "models": registry.status_summary(),
    }


@router.get("/metrics", summary="Retrieve real measured evaluation metrics from disk")
def models_metrics(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    """Serve actual JSON evaluation artifacts produced by training/evaluation scripts."""
    eval_dir = Path(settings.evaluation_dir)
    crop_summary = _safe_load_json(eval_dir / "crop_metrics" / "crop_training_summary.json")
    crop_test = _safe_load_json(eval_dir / "crop_metrics" / "selected_model_test_metrics.json")

    disease_metrics_dir = eval_dir / "disease_metrics"
    disease_reports: dict[str, Any] = {}
    if disease_metrics_dir.exists():
        for json_file in sorted(disease_metrics_dir.glob("*.json")):
            data = _safe_load_json(json_file)
            if data is not None:
                disease_reports[json_file.stem] = data

    return {
        "success": True,
        "crop_recommendation": {
            "available": crop_summary is not None,
            "summary": crop_summary,
            "selected_held_out_test": crop_test,
        },
        "disease_detection": {
            "available": bool(disease_reports),
            "reports": disease_reports,
            "note": (
                None
                if disease_reports
                else "No real disease detection evaluation metrics found yet."
            ),
        },
    }
