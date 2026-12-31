# AgriSense AI — Day 9 Integration Architecture

```text
React Frontend (Vite + TS + Tailwind v4 + Recharts)
 ├── LocationContext (shared browser-local selected location via localStorage)
 ├── /                     Unified Dashboard (calls GET /api/v1/dashboard/summary)
 ├── /crop-recommendation  POST /api/v1/crop/recommend
 ├── /disease-detection    POST /api/v1/disease/predict & /explain
 ├── /weather              GET /api/v1/weather/{geocode,summary}
 ├── /assistant            POST /api/v1/assistant/chat & GET /{health,sources}
 ├── /prediction-history   GET /api/v1/predictions/history
 ├── /model-performance    GET /api/v1/models/metrics
 └── /settings             GET /api/v1/{health,models/status}
                │
                ▼
FastAPI Backend (backend/app/main.py)
 └── GET /api/v1/dashboard/summary
      ├── ModelRegistry (singleton: RandomForest + MobileNetV3-Small + flags)
      ├── SQLAlchemy (prediction_logs -> latest, distributions, activity_by_date)
      ├── weather_service.get_weather_summary() (Open-Meteo, isolated try/except)
      └── RAGService.health_status() (FAISS IndexFlatIP + MiniLM-L6-v2, isolated)
```

## Fault Isolation Design
Each section in `build_dashboard_summary()` catches and logs failures independently:
- Missing disease model → `models_loaded.disease_detection: false`; dashboard still returns `200 OK`.
- Unselected location → `weather.status: "location_not_selected"`; never invents coordinates.
- Weather API timeout/outage → `weather.status: "unavailable"`; rest of dashboard remains live.
- Unbuilt RAG index → `assistant.available: false`; rest of dashboard remains live.
- Empty database → empty arrays (`[]`) and `null` latest items; zero fabricated stats.

## Auth Honesty
`auth_scoping` is explicitly returned as `"not_implemented_dev_mode"` until JWT authentication & per-user ownership scoping are added. No fake login or mock user isolation is claimed.
