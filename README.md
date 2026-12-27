# AgriSense AI

**Multimodal Smart Agriculture & Crop Intelligence Platform**

AgriSense AI is an end-to-end agricultural decision-support platform combining computer vision, tabular machine learning, environmental risk monitoring, and retrieval-augmented generation (RAG). Built with open-source tools on a ₹0 budget target.

> **Disclaimer:** AgriSense AI is an experimental decision-support prototype and academic research project. Predictions are **not** definitive agronomic diagnoses or guaranteed crop-yield recommendations.

---

## Current Status — Day 1 Foundation

- Repository architecture created
- Python 3.11 virtual environment (`.venv`) configured
- FastAPI backend skeleton with real `/health` and `/api/v1/health` endpoints and SQLAlchemy database check (SQLite dev default, PostgreSQL/Supabase-ready)
- React + Vite + TypeScript + Tailwind CSS frontend shell connected live to `/health`
- Git repository and `.gitignore` configured
- **Not yet implemented:** model training, dataset downloads, authentication routes, weather integration, RAG pipeline, Dockerfiles (planned across Weeks 1–4)
- **No fabricated metrics or mock predictions** are included anywhere in this repository

---

## Local Hardware Notes

During Day 1 inspection, this machine was identified as:
- **OS:** macOS 15.7.5 (`x86_64`)
- **CPU:** Intel Core i3-1000NG4 @ 1.10 GHz (4 logical cores)
- **RAM:** 8 GB
- **Disk Free:** ~58 GiB
- **GPU:** None (CPU-only)

**Implication:** Deep learning CNN training (PlantVillage ~54K images) should run on **Google Colab (free GPU)** or Kaggle Notebooks, saving trained weights and measured evaluation artifacts into `storage/models/` and `evaluation/`. Local hardware is well-suited for backend/frontend development, tabular ML (Crop Recommendation), testing, and lightweight CPU inference.

---

## Project Structure

```text
AgriSense-AI/
├── backend/
│   ├── app/
│   │   ├── core/          # Settings & environment configuration
│   │   ├── database/      # SQLAlchemy engine, session & DB health check
│   │   ├── routes/        # FastAPI route modules
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # Business logic & model inference wrappers
│   │   └── main.py        # FastAPI app entry point
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── services/      # Axios API client
│   │   ├── App.tsx        # Day 1 live status shell
│   │   ├── index.css      # Tailwind CSS v4 theme
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── ai_models/
│   ├── disease_detection/     # CNN training, evaluation, Grad-CAM (Week 1)
│   ├── crop_recommendation/   # LogReg, RF, XGBoost + SHAP (Week 1)
│   ├── weather_intelligence/  # Open-Meteo rules & analytics (Week 2)
│   ├── rag_assistant/         # ICAR/TNAU FAISS retrieval pipeline (Week 3)
│   └── requirements-ml.txt    # Heavy ML/DL deps (install on Colab / separate env)
├── datasets/
│   ├── raw/
│   └── processed/
├── evaluation/
│   ├── disease_metrics/
│   ├── crop_metrics/
│   ├── confusion_matrices/
│   └── model_comparison/
├── storage/
│   ├── uploads/
│   ├── gradcam/
│   └── models/
├── docs/
├── scripts/
├── tests/
│   └── test_health.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, Vite 6, TypeScript, Tailwind CSS v4, React Router, Axios, Lucide Icons |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, Uvicorn |
| Database | SQLite (local zero-config dev), PostgreSQL / Supabase (production) |
| ML / CV (Week 1+) | PyTorch, torchvision, Scikit-learn, XGBoost, SHAP, Grad-CAM |
| NLP / RAG (Week 3+) | Sentence Transformers, FAISS |
| Weather (Week 2+) | Open-Meteo API (no API key required) |
| Testing | pytest, httpx (`TestClient`), TypeScript type check & Vite build |

---

## Quick Start (Local Development)

### 1. Environment variables
```bash
cp .env.example .env
```

### 2. Python backend
```bash
# Create virtual environment with Python 3.11 (recommended for ML compatibility)
python3.11 -m venv .venv

# Install core backend dependencies
.venv/bin/pip install -r requirements.txt

# Run tests
.venv/bin/pytest

# Start FastAPI server (http://127.0.0.1:8000)
.venv/bin/uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs: `http://127.0.0.1:8000/docs`
Health check: `http://127.0.0.1:8000/health`

### 3. React frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend URL: `http://127.0.0.1:5173`

---

## Roadmap

- **Day 1 (Done):** Environment inspection, repo structure, Python 3.11 venv, FastAPI skeleton, React/Vite/TS frontend, Git, `.env.example`, README, smoke tests.
- **Week 1:** Download PlantVillage, PlantDoc & Crop Recommendation datasets; train and evaluate MobileNetV3 / EfficientNet-B0 (on Colab GPU) and LogReg / Random Forest / XGBoost (tabular ML); export real metrics and artifacts.
- **Week 2:** Full SQLAlchemy schema & migrations, Auth (single JWT source of truth), Open-Meteo weather integration, Green/Yellow/Red alert engine (with Disease × Weather fusion), inference routes.
- **Week 3:** Full React dashboard pages (Disease Detection, Crop Recommendation, Weather, Assistant, History, Alerts, Model Performance), curated ICAR/TNAU RAG engine with citations.
- **Week 4:** Grad-CAM & SHAP visualizations, Docker/deployment config (Vercel + Hugging Face Spaces / free host), comprehensive tests, final documentation & demo.

---

## Planned Endpoints (Full Target)

| Method | Path | Milestone |
| --- | --- | --- |
| GET | `/` | Day 1 (implemented) |
| GET | `/health`, `/api/v1/health` | Day 1 (implemented) |
| POST | `/auth/register`, `/auth/login` | Week 2 |
| POST | `/disease/predict` | Week 2 |
| POST | `/crop/recommend` | Week 2 |
| GET | `/weather/current`, `/weather/risk` | Week 2 |
| POST | `/assistant/ask` | Week 3 |
| GET | `/analytics/dashboard` | Week 2–3 |
| GET | `/predictions/history` | Week 2 |
| GET | `/models/metrics` | Week 2 |
| GET | `/alerts` | Week 2 |
