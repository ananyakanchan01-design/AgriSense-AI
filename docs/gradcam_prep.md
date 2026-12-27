# Grad-CAM Explainability Preparation (Day 3 → Day 4)

No heatmaps or fake explanations are generated on Day 3. This document defines the exact
target layers and hooks prepared inside `ai_models/disease_detection/train.py` and
`predict.py` so Day 4 can wire real Grad-CAM directly into the trained PyTorch checkpoint.

---

## Target Convolutional Layers (torchvision)

Each trained checkpoint stores its exact `gradcam_target_layer` metadata key:

| Architecture | Target Module Path | Spatial Output (at 224×224 input) | Rationale |
| --- | --- | --- | --- |
| `mobilenet_v3_small` | `features.12` | `7 × 7` feature maps | Final convolutional projection before global average pooling; preserves coarse leaf lesion localization. |
| `mobilenet_v3_large` | `features.16` | `7 × 7` feature maps | Final inverted-residual/1×1 conv block before pooling. |
| `efficientnet_b0` | `features.8` | `7 × 7` feature maps | Final `Conv2dNormActivation` (1280 channels) before adaptive average pooling. |

---

## Day 4 Implementation Plan

1. Create `ai_models/disease_detection/gradcam.py`:
   - Resolve target module via `dict(model.named_modules())[target_layer_name]`.
   - Register forward hook (captures activation map `A ∈ R^{C×H×W}`) and full backward hook (captures gradients `∂y_c / ∂A`).
   - Run forward pass on preprocessed `(1, 3, 224, 224)` RGB tensor with gradients enabled (do **not** wrap in `torch.no_grad()`).
   - Backpropagate the target class logit `y_c`.
   - Compute channel weights via global average pooling of gradients: `α_k = mean(∂y_c / ∂A_k)`.
   - Compute `CAM = ReLU(Σ_k α_k · A_k)`, min-max normalize to `[0, 1]`, and resize to original leaf image dimensions.
   - Blend heatmap (`cv2`/Matplotlib colormap) over the original uploaded RGB image and save under `storage/gradcam/<prediction_id>.png`.
   - Remove hooks cleanly in a `finally:` block so repeated API requests never leak memory.
2. Expose Grad-CAM image path/URL alongside `/disease/predict` response in FastAPI.
3. Add a sanity test confirming Grad-CAM output matches input spatial size, contains finite values in `[0, 1]`, and is never blank/constant on a real checkpoint.

---

## Important Note

- If serving inference later via ONNX Runtime to save RAM, keep a lightweight PyTorch CPU path **or** generate Grad-CAM only on demand, because ONNX inference graphs do not retain gradients.
- Grad-CAM highlights *what* influenced the model's prediction; it does not prove causal disease biology. Always pair with the model confidence & uncertain/OOD threshold.
