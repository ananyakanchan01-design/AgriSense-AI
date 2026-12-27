from pydantic import BaseModel, Field


class DiseaseCandidate(BaseModel):
    class_name: str
    class_id: int
    confidence: float = Field(..., ge=0.0, le=1.0)


class DiseasePredictionDetail(BaseModel):
    class_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    top_k: list[DiseaseCandidate] = Field(default_factory=list)
    model_name: str
    model_version: str
    gradcam_target_layer: str | None = None
    inference_time_ms: float | None = None


class DiseasePredictResponse(BaseModel):
    success: bool = True
    prediction: DiseasePredictionDetail
    prediction_id: int | None = None
    disclaimer: str = (
        "AI prediction is informational only and must be verified with an agricultural expert. "
        "Model confidence is NOT disease severity or a guarantee of diagnosis."
    )


class DiseaseExplainResponse(BaseModel):
    success: bool = True
    class_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    model_name: str
    model_version: str
    target_layer: str
    heatmap_image_base64: str
    image_mime_type: str = "image/png"
    limitations: str = (
        "Grad-CAM highlights spatial regions that influenced the model's logit for the predicted class. "
        "Highlighted regions are NOT proof of disease biology or severity."
    )
