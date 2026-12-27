import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import PredictionRecord
from backend.app.database.session import get_db
from backend.app.schemas.common import PredictionHistoryItem, PredictionHistoryResponse

router = APIRouter(prefix="/predictions", tags=["Prediction History"])


@router.get(
    "/history",
    response_model=PredictionHistoryResponse,
    summary="List persisted prediction records (newest first)",
)
def get_prediction_history(
    module: str | None = Query(
        default=None,
        description="Optional filter: 'crop_recommendation' or 'disease_detection'.",
    ),
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PredictionHistoryResponse:
    """Return real persisted prediction records from SQLAlchemy storage."""
    stmt = select(PredictionRecord).order_by(PredictionRecord.created_at.desc()).limit(limit)
    if module:
        stmt = stmt.where(PredictionRecord.module == module)

    records = db.execute(stmt).scalars().all()
    items = []
    for rec in records:
        try:
            inp = json.loads(rec.input_summary_json)
        except Exception:
            inp = {}
        items.append(
            PredictionHistoryItem(
                id=rec.id,
                module=rec.module,
                model_name=rec.model_name,
                model_version=rec.model_version,
                predicted_label=rec.predicted_label,
                confidence=rec.confidence,
                input_summary=inp,
                created_at=rec.created_at,
            )
        )
    return PredictionHistoryResponse(count=len(items), items=items)
