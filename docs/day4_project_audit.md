# AgriSense AI — Day 4 Project Audit (Days 1–3)

> Audited empirically on `2026-12-27` against actual files, datasets, model artifacts, and live command executions in `/Users/macsolution/Documents/AgriSense-AI`.  
> No component is marked `PASS` based solely on source code existence.

---

## Audit Summary Table

| Day | Feature / Deliverable | Expected Files | Actual Status | Evidence / Command | Problem Found | Required Action |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | React + Vite + TS Frontend | `frontend/package.json`, `src/App.tsx`, `vite.config.ts` | **PASS** | `npm run lint --prefix frontend` exited `0` (also `vite build` passed Day 2) | None | Later connect Day 4 endpoints to UI |
| 1 | FastAPI Backend Skeleton | `backend/app/main.py`, `core/config.py`, `routes/health.py` | **PARTIAL** | Imports cleanly; `test_health.py` passes | `routes/health.py` hardcodes `models_loaded` as `false` instead of checking real model registry | Replace with dynamic `ModelRegistry` status in Day 4 Phase 2/6 |
| 1 | Project Directory Structure | `backend/`, `frontend/`, `ai_models/`, `datasets/`, `evaluation/`, `storage/`, `docs/`, `tests/`, `scripts/` | **PASS** | Inspected all directories via `ls`/`find` | `backend/app/api/`, `ml/`, `utils/`, `tests/` not yet created | Add clean modular backend subpackages without duplicating existing files |
| 1 | Python Virtual Env & Deps | `.venv/`, `requirements.txt`, `backend/requirements.txt` | **PASS** | Python `3.11.17` venv active; `sklearn 1.9.1`, `pandas 3.1.2`, `numpy 2.4.6`, `matplotlib 3.11.2`, `pillow 13.0.0`, `joblib 1.6.0` verified | `xgboost` wheel installed but fails to import (`libomp.dylib` missing on Intel macOS); `torch`/`torchvision` not installed (no GPU, 8 GB RAM) | Document cleanly; do not fabricate CNN or XGBoost results locally |
| 1 | Git Repo & `.gitignore` | `.git/`, `.gitignore` | **PASS** | 3 clean commits on `main` (`3c663ee`, `a9d40cd`, `74c798c`); raw data, `.joblib`, `.npz`, `.env`, `.venv` ignored | Local commits not yet pushed to GitHub remote `origin` | User runs `git push -u origin main` |
| 1 | `.env.example` & Config | `.env.example`, `backend/app/core/config.py` | **PASS** | `.env.example` exists; `Settings` falls back cleanly to SQLite dev defaults | No `.env` file locally (optional for SQLite dev); add `MAX_UPLOAD_SIZE_MB` & `DISEASE_MODEL_ARCH` | Update `.env.example` & `config.py` |
| 1 | README & Setup Docs | `README.md` | **PASS** | Exists with hardware notes, structure, quick start | Update API table once Day 4 endpoints land | Update during Phase 9 |
| 2 | Crop Recommendation Raw Dataset | `datasets/raw/Crop_recommendation.csv` | **PASS** | File exists (`150,034` bytes); `2,200` rows, 22 classes × 100, 0 NaNs, 0 duplicates | None | None |
| 2 | Crop Recommendation Splits & Leakage Check | `datasets/processed/crop_recommendation/{train,val,test}.csv`, `*_scaled.npz`, `storage/models/crop_preprocessing/` | **PASS** | Verified live: `1540 / 330 / 330` rows, **0 overlapping rows** across train/val/test, **0 NaNs**, **22 classes** in every split; `scaler.joblib` & `preprocessing_config.json` exist | None | None |
| 2 | Crop Dataset Reports & Charts | `evaluation/dataset_report.md`, `dataset_summary.json`, `evaluation/dataset_figures/*.png` | **PASS** | Verified real measured stats in `dataset_report.md` and 3 PNGs present | None | None |
| 2 | PlantVillage Dataset & Splits | `datasets/raw/plantvillage/`, `datasets/processed/plantvillage/` | **NOT FOUND** | `ls` confirmed neither raw nor processed PlantVillage directory exists | Large dataset not downloaded locally (CPU-only 8 GB Intel i3 Mac) | Download & preprocess on Google Colab (GPU) or via `scripts/download_datasets.py --dataset plantvillage --plantvillage-source github-sparse` |
| 3 | Crop Model Artifacts & Config | `storage/models/crop_recommendation/{best_model,logistic_regression,random_forest}.joblib`, `model_metadata.json` | **PASS** | Files exist (`best_model.joblib` 2.67 MB, `logistic_regression.joblib` 3.0 KB, `model_metadata.json`) | XGBoost skipped locally due to missing `libomp.dylib` | Run XGBoost in Colab/Linux/Docker |
| 3 | Real Crop Model Inference | `ai_models/crop_recommendation/predict.py` | **PASS** | Executed live: `{'recommended_crop': 'rice', 'confidence': 0.9058, 'model_name': 'random_forest', 'model_version': 'crop_rec_v1', ...}` | First cold call took `116.4 ms` (steady-state batch latency `0.36 ms/sample`); load once at startup! | Load once via `ModelRegistry` singleton on FastAPI startup |
| 3 | Crop Evaluation Metrics & Plots | `evaluation/crop_metrics/*.json`, `evaluation/confusion_matrices/*.png`, `evaluation/metrics/crop_model_comparison.{md,csv}`, `evaluation/model_comparison/crop_model_comparison.png` | **PASS** | All JSON, CSV, MD, and PNG files exist with real measured metrics (`random_forest` val macro F1 `0.9970`, held-out test macro F1 `0.9939`) | None | Expose via `GET /api/v1/models/metrics` |
| 3 | Disease Detection Model Checkpoint | `storage/models/disease_detection/<arch>/best_model.pt` | **NOT FOUND** | `storage/models/disease_detection/` does not exist; `evaluation/disease_metrics/` empty | No PlantVillage dataset & no GPU locally; PyTorch not installed in `.venv` | Wire real `POST /api/v1/disease/predict` & `/explain` with honest `503` until real checkpoint + PyTorch are available. Do **not** mock predictions or heatmaps. |
| 3 | Grad-CAM Preparation | `docs/gradcam_prep.md`, target layers in `train.py` | **PASS** | Registered `mobilenet_v3_small`→`features.12`, `mobilenet_v3_large`→`features.16`, `efficientnet_b0`→`features.8` | Live Grad-CAM execution blocked on real checkpoint + PyTorch | Implement real hook-based `gradcam_service.py` and verify unit logic cleanly + document real-image test command for Colab |

---

## Key Audit Findings & Day 4 Fixes

1. **Bug fixed:** `backend/app/routes/health.py` returned hardcoded `models_loaded: all false` even though `crop_recommendation` (`random_forest`, `crop_rec_v1`) is genuinely trained and loadable. Day 4 replaces this with a real startup singleton `ModelRegistry`.
2. **Backend organization gap:** Add `backend/app/core/logging.py`, `backend/app/api/routes/`, `backend/app/ml/model_loader.py`, `backend/app/utils/image_validation.py`, `backend/app/services/{crop,disease,gradcam}_service.py`, `backend/app/database/models.py`, and `backend/tests/` while keeping `/health` backwards-compatible for existing tests and frontend.
3. **Persistence gap:** Add minimal SQLAlchemy `PredictionRecord` table (`prediction_logs`) so `POST /api/v1/crop/recommend` persists real prediction history and `GET /api/v1/predictions/history` serves it honestly.
4. **Honest blocker (do not fake):** PlantVillage dataset, PyTorch, and trained CNN checkpoint are absent locally. Disease endpoints and Grad-CAM must be **real implementations** returning `HTTP 503 Service Unavailable` with clear actionable details when the checkpoint/runtime is absent — never random predictions or decorative heatmaps.
