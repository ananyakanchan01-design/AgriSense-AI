from pydantic import BaseModel, Field


class CropRecommendRequest(BaseModel):
    """Soil and weather features with documented agronomic domain bounds."""

    N: float = Field(..., ge=0.0, le=300.0, description="Soil Nitrogen (kg/ha)", examples=[90.0])
    P: float = Field(..., ge=0.0, le=300.0, description="Soil Phosphorus (kg/ha)", examples=[42.0])
    K: float = Field(..., ge=0.0, le=350.0, description="Soil Potassium (kg/ha)", examples=[43.0])
    temperature: float = Field(..., ge=-10.0, le=60.0, description="Ambient temperature (°C)", examples=[20.8])
    humidity: float = Field(..., ge=0.0, le=100.0, description="Relative humidity (%)", examples=[82.0])
    ph: float = Field(..., ge=0.0, le=14.0, description="Soil pH (0–14 scale)", examples=[6.5])
    rainfall: float = Field(..., ge=0.0, le=1000.0, description="Rainfall (mm)", examples=[202.9])
    top_k: int = Field(default=3, ge=1, le=10, description="Number of ranked crop alternatives to return")


class CropCandidate(BaseModel):
    crop: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class CropPredictionDetail(BaseModel):
    recommended_crop: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    top_k: list[CropCandidate]
    feature_order: list[str]
    model_name: str
    model_version: str
    inference_time_ms: float


class CropRecommendResponse(BaseModel):
    success: bool = True
    prediction: CropPredictionDetail
    prediction_id: int | None = None
    disclaimer: str = (
        "Experimental recommendation based on a benchmark dataset. Actual crop suitability "
        "depends on local soil health, climate, season, irrigation, and agronomic guidance."
    )
