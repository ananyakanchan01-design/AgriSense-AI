"""Real Grad-CAM explainability service for PyTorch CNN leaf disease models.

Implements genuine forward/backward activation-gradient weighting:
    alpha_k = mean(d(y_c) / d(A_k))
    CAM     = ReLU(sum_k(alpha_k * A_k))

Never generates random or decorative heatmaps. Returns HTTP 503 cleanly when
no real trained checkpoint or PyTorch runtime is available.
"""

from __future__ import annotations

import base64
import io
import logging
from typing import Any

import numpy as np
from fastapi import HTTPException, status
from PIL import Image

from backend.app.ml.model_loader import ModelRegistry
from backend.app.schemas.disease import DiseaseExplainResponse
from backend.app.utils.image_validation import ValidatedImageUpload

logger = logging.getLogger(__name__)


def normalize_cam(cam: np.ndarray) -> np.ndarray:
    """Safely apply ReLU and min-max normalize a 2D CAM array into [0, 1]."""
    arr = np.asarray(cam, dtype=np.float32)
    arr = np.maximum(arr, 0.0)
    min_val = float(arr.min())
    max_val = float(arr.max())
    denom = max_val - min_val
    if not np.isfinite(denom) or denom < 1e-8:
        return np.zeros_like(arr, dtype=np.float32)
    normalized = (arr - min_val) / denom
    return np.clip(np.nan_to_num(normalized, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)


def overlay_heatmap_on_rgb(
    original_rgb: Image.Image,
    cam_2d: np.ndarray,
    alpha: float = 0.45,
) -> bytes:
    """Resize a normalized [0, 1] 2D CAM to original image size and alpha-blend."""
    import matplotlib

    norm = normalize_cam(cam_2d)
    width, height = original_rgb.size
    cam_resized = np.asarray(
        Image.fromarray((norm * 255.0).astype(np.uint8)).resize((width, height), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0

    cmap = matplotlib.colormaps["jet"]
    heatmap_rgb = (cmap(cam_resized)[..., :3] * 255.0).astype(np.float32)
    base_rgb = np.asarray(original_rgb.convert("RGB"), dtype=np.float32)

    blended = np.clip((1.0 - alpha) * base_rgb + alpha * heatmap_rgb, 0.0, 255.0).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(blended).save(buf, format="PNG")
    return buf.getvalue()


def compute_gradcam_for_model(
    model: Any,
    input_tensor: Any,
    target_layer_name: str,
    target_class_idx: int | None = None,
) -> tuple[np.ndarray, int, float]:
    """Compute real Grad-CAM map from a PyTorch model using forward/backward hooks."""
    import torch

    modules = dict(model.named_modules())
    if target_layer_name not in modules:
        raise ValueError(
            f"Target Grad-CAM layer '{target_layer_name}' not found in model architecture."
        )
    target_module = modules[target_layer_name]

    activations: list[Any] = []
    gradients: list[Any] = []

    def _forward_hook(_module, _inp, output):
        activations.append(output.detach())

    def _backward_hook(_module, _grad_input, grad_output):
        if grad_output and grad_output[0] is not None:
            gradients.append(grad_output[0].detach())

    fwd_handle = target_module.register_forward_hook(_forward_hook)
    bwd_handle = target_module.register_full_backward_hook(_backward_hook)

    try:
        model.eval()
        model.zero_grad(set_to_none=True)
        tensor = input_tensor.clone().detach().requires_grad_(True)
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1)[0]

        if target_class_idx is None:
            class_idx = int(torch.argmax(probs).item())
        else:
            class_idx = int(target_class_idx)
            if class_idx < 0 or class_idx >= int(probs.shape[0]):
                raise ValueError(
                    f"target_class_idx={class_idx} is out of range for model with {int(probs.shape[0])} classes."
                )
        confidence = float(probs[class_idx].item())

        score = logits[0, class_idx]
        score.backward()

        if not activations or not gradients:
            raise RuntimeError("Grad-CAM hooks did not capture activations or gradients.")

        act = activations[0][0]  # (C, H, W)
        grad = gradients[0][0]   # (C, H, W)
        weights = grad.mean(dim=(1, 2), keepdim=True)  # (C, 1, 1)
        cam = (weights * act).sum(dim=0).cpu().numpy()
        return normalize_cam(cam), class_idx, confidence
    finally:
        fwd_handle.remove()
        bwd_handle.remove()


def generate_gradcam_explanation(
    image: ValidatedImageUpload,
    registry: ModelRegistry,
    target_class_idx: int | None = None,
) -> DiseaseExplainResponse:
    if not registry.disease_status.available or registry.disease_predictor is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Grad-CAM explanation requires a loaded PyTorch disease model checkpoint. "
                f"Status: {registry.disease_status.error or 'checkpoint missing'}"
            ),
        )

    predictor = registry.disease_predictor
    target_layer = predictor.gradcam_target_layer
    try:
        original_rgb = Image.open(io.BytesIO(image.content)).convert("RGB")
        input_tensor = predictor.eval_transform(original_rgb).unsqueeze(0).to(predictor.device)
        cam_2d, class_idx, confidence = compute_gradcam_for_model(
            model=predictor.model,
            input_tensor=input_tensor,
            target_layer_name=target_layer,
            target_class_idx=target_class_idx,
        )
        png_bytes = overlay_heatmap_on_rgb(original_rgb, cam_2d, alpha=0.45)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Grad-CAM generation failed.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Grad-CAM explanation could not be generated.",
        ) from exc

    class_name = predictor.id_to_label.get(class_idx, str(class_idx))
    encoded = base64.b64encode(png_bytes).decode("ascii")
    return DiseaseExplainResponse(
        class_name=class_name,
        confidence=round(confidence, 6),
        model_name=predictor.arch,
        model_version=str(registry.disease_status.model_version or "disease_v1"),
        target_layer=target_layer,
        heatmap_image_base64=encoded,
    )
