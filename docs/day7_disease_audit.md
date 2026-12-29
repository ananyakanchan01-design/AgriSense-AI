# AgriSense AI — Day 7 Disease Detection Infrastructure Audit

> Inspected empirically on `2026-12-29` in `/Users/macsolution/Documents/AgriSense-AI` (commit `c366e20`).

---

## 1. Local Environment & Dataset Reality

| Component | Status | Finding |
| --- | --- | --- |
| Local compute | **CPU-ONLY** | Intel Core i3-1000NG4 (4 logical cores), 8 GB RAM, no CUDA/MPS GPU |
| PyTorch / torchvision | **NOT INSTALLED** | Intentionally deferred in `ai_models/requirements-ml.txt` to avoid multi-GB CPU install on 8 GB RAM Mac |
| PlantVillage raw dataset | **NOT PRESENT** | `datasets/raw/plantvillage/` does not exist locally |
| PlantVillage processed splits | **NOT PRESENT** | `datasets/processed/plantvillage/` does not exist locally |
| Trained checkpoint | **NOT PRESENT** | `storage/models/disease_detection/` does not exist locally |
| Existing disease evaluation metrics | **EMPTY** | `evaluation/disease_metrics/` has only `.gitkeep` |

**Conclusion:** Real CNN training **must** execute on **Google Colab (free T4 GPU)** via `notebooks/AgriSense_Disease_Training.ipynb`. No metrics, checkpoints, predictions, or Grad-CAM heatmaps are fabricated locally.

## 2. Codebase Contract Audit

| File | Status | Findings & Fix Applied |
| --- | --- | --- |
| `ai_models/disease_detection/dataset.py` | **PASS** | Supports `IMAGE_SIZE=(224, 224)`, MD5 hashing, PIL readability validation, `load_label_mapping()`, manifest loader, lazy PyTorch `Dataset`. |
| `ai_models/disease_detection/train.py` | **PASS** | Supports `mobilenet_v3_small` (`features.12`), `mobilenet_v3_large` (`features.16`), `efficientnet_b0` (`features.8`), pretrained weights, augmentation vs deterministic eval, AdamW, cosine LR, class weights, early stopping on val macro F1. |
| `ai_models/disease_detection/evaluate.py` | **PASS** | Evaluates held-out test set once, saves JSON + confusion matrix PNG, flags preliminary subsets honestly. |
| `ai_models/disease_detection/predict.py` | **PARTIAL → FIXED** | Did not read `model_metadata.json` (`model_version`) or honor saved `image_size`/`normalize_mean`/`normalize_std`; lacked explicit `weights_only=False` compatibility for PyTorch 2.6+ metadata dicts. **Fixed in Day 7.** |
| `backend/app/ml/model_loader.py` | **PARTIAL → FIXED** | Used `predictor.config.get("trained_at_utc", "disease_v1")` instead of `predictor.metadata.get("model_version")`. **Fixed in Day 7.** |
| `backend/app/services/disease_service.py` | **PASS** | Preserves API contract, validates image via temp file, persists real predictions, honestly returns HTTP `503` when unavailable. |
| `backend/app/services/gradcam_service.py` | **PARTIAL → FIXED** | Real forward/backward hooks, safe zero-range normalization, original-dimension overlay, cleanup in `finally:`. Added bounds check on optional `target_class_idx` so invalid indices return `400` instead of `500`. **Fixed in Day 7.** |
| `backend/app/api/routes/models.py` | **PASS** | Automatically loads all `evaluation/disease_metrics/*.json` files once imported from Colab. |
| `backend/tests/test_api.py` | **PASS** | Verifies honest `503` on `/predict` and `/explain`, `400`/`415` upload guards, and Grad-CAM math/overlay unit tests. |
| `.gitignore` | **PASS** | Ignores `*.pt`, `*.pth`, `datasets/raw/*`, `datasets/processed/*`, `storage/models/*` — large model artifacts stay out of Git. |
