# AgriSense AI — Day 5 Frontend Audit

> Inspected on `2026-12-27` prior to implementing Day 5 changes.

---

## 1. Existing Frontend State

| Item | Status | Findings |
| --- | --- | --- |
| React / Vite / TypeScript | **PASS** | `react ^19.0.0`, `vite ^6.0.5`, `typescript ^5.7.2`, strict mode enabled in `tsconfig.json` |
| Tailwind CSS | **PASS** | Tailwind CSS v4 (`@tailwindcss/vite`) configured with deep forest-green theme tokens (`forest-950` → `forest-50`) |
| React Router | **INSTALLED, UNUSED** | `react-router-dom ^7.1.1` wrapped in `main.tsx`, but `App.tsx` renders only a single Day 1 status page |
| Axios | **PASS** | `axios ^1.7.9` installed; `src/services/api.ts` only exposes `fetchHealth()` calling unprefixed `/health` |
| Lucide Icons | **PASS** | `lucide-react ^0.468.0` installed |
| Recharts | **MISSING** | Needed for crop top-k probabilities, prediction history distribution, and model comparison charts |
| Modular API layer | **MISSING** | Needs `src/api/{client,health,crop,disease,models,predictions}.ts`, `src/types/`, `src/utils/` |
| Pages & Layout | **MISSING** | Needs responsive sidebar layout + 6 pages: Dashboard, Disease Detection, Crop Recommendation, Prediction History, Model Performance, Settings |
| Frontend tests | **NONE** | No frontend test runner configured yet (TypeScript compile + Vite production build + live browser/API verification will be run) |
| `.env` for Vite | **MISSING (optional)** | `VITE_API_BASE_URL` defaults safely to `http://127.0.0.1:8000` |

## 2. Backend Contract Verification (Day 4 FastAPI)

| Endpoint | Verified Contract |
| --- | --- |
| `GET /api/v1/health` | Returns `status`, `app_name`, `version`, `environment`, `database_connected`, `models_loaded`, `message` |
| `GET /api/v1/models/status` | Returns `success`, `models.crop_recommendation`, `models.disease_detection` with real `available`, `model_name`, `model_version`, `error` |
| `GET /api/v1/models/metrics` | Returns real JSON metrics from `evaluation/crop_metrics/` and `evaluation/disease_metrics/` |
| `POST /api/v1/crop/recommend` | Accepts `{ N, P, K, temperature, humidity, ph, rainfall, top_k }`; enforces domain bounds; persists to `prediction_logs` |
| `POST /api/v1/disease/predict` | Accepts multipart `file` (`JPEG`/`PNG`, max 10 MB); returns real prediction or honest `HTTP 503` |
| `POST /api/v1/disease/explain` | Accepts multipart `file`; returns real Grad-CAM base64 PNG or honest `HTTP 503` |
| `GET /api/v1/predictions/history` | Accepts optional `module` and `limit`; returns persisted `items` ordered newest-first |

## 3. Fixes & Plan for Day 5

1. Install `recharts` cleanly.
2. Migrate API client from single-function `src/services/api.ts` (keeping a re-export shim so nothing breaks) to modular `src/api/*` using `VITE_API_BASE_URL` and typed error handling for network errors, `400`, `413`, `415`, `422`, `503`, `500`.
3. Build a clean forest-green SaaS layout with desktop sidebar, top bar, and mobile slide-over drawer.
4. Implement all 6 connected pages with **zero** fake predictions, **zero** invented metrics, and an **honest `503` unavailable state** for Disease Detection & Grad-CAM.
