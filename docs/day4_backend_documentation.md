# AgriSense AI — Day 4 Backend API Documentation

Interactive Swagger UI is served at **`http://127.0.0.1:8000/docs`** (ReDoc at `/redoc`, OpenAPI schema at `/openapi.json`).

---

## Starting the Backend

```bash
cd /Users/macsolution/Documents/AgriSense-AI
.venv/bin/uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Configuration is loaded from `.env` (see `.env.example`). Defaults work immediately with local SQLite (`agrisense_dev.db`).

---

## Endpoints

| Method | Path | Status Today | Purpose |
| --- | --- | --- | --- |
| `GET` | `/` | Live | API root metadata |
| `GET` | `/health` | Live | Unprefixed health alias (Day 1 frontend compatibility) |
| `GET` | `/api/v1/health` | Live | API health, DB check, dynamic `models_loaded` flags |
| `GET` | `/api/v1/models/status` | Live | Per-model availability, version, artifact path, load errors |
| `GET` | `/api/v1/models/metrics` | Live | Real measured evaluation JSONs from `evaluation/` |
| `POST` | `/api/v1/crop/recommend` | **Live (real Random Forest)** | Top-k crop recommendation with persisted history |
| `POST` | `/api/v1/disease/predict` | Honest `503` until trained | JPEG/PNG leaf disease prediction |
| `POST` | `/api/v1/disease/explain` | Honest `503` until trained | Real forward/backward Grad-CAM PNG overlay (base64) |
| `GET` | `/api/v1/predictions/history` | Live | Query persisted prediction history (`module`, `limit`) |

---

## Example `curl` Commands

```bash
# 1. Health check
curl http://127.0.0.1:8000/api/v1/health

# 2. Model availability & versions
curl http://127.0.0.1:8000/api/v1/models/status

# 3. Real evaluation metrics
curl http://127.0.0.1:8000/api/v1/models/metrics

# 4. Crop recommendation (real trained Random Forest model)
curl -X POST http://127.0.0.1:8000/api/v1/crop/recommend \
  -H "Content-Type: application/json" \
  -d '{"N":90,"P":42,"K":43,"temperature":20.8,"humidity":82.0,"ph":6.5,"rainfall":202.9,"top_k":3}'

# 5. Prediction history
curl "http://127.0.0.1:8000/api/v1/predictions/history?module=crop_recommendation&limit=10"

# 6. Disease prediction (returns 503 truthfully until real checkpoint + PyTorch are loaded)
curl -X POST http://127.0.0.1:8000/api/v1/disease/predict \
  -F "file=@/path/to/leaf.jpg;type=image/jpeg"

# 7. Grad-CAM explanation (returns 503 truthfully until real checkpoint + PyTorch are loaded)
curl -X POST http://127.0.0.1:8000/api/v1/disease/explain \
  -F "file=@/path/to/leaf.jpg;type=image/jpeg"
```

---

## Validation & Error Codes

- `400 Bad Request`: empty or corrupted image bytes (magic-byte / Pillow integrity check failed)
- `413 Request Entity Too Large`: upload exceeds `MAX_UPLOAD_SIZE_MB` (default `10 MB`)
- `415 Unsupported Media Type`: non-JPEG/PNG MIME type or decoded format
- `422 Unprocessable Entity`: Pydantic validation error on crop soil/weather bounds (`N`, `P`, `K`, `temperature`, `humidity`, `ph`, `rainfall`, `top_k`)
- `503 Service Unavailable`: model artifact or required ML runtime (PyTorch) is not loaded — never substituted with fake outputs
- `500 Internal Server Error`: safe generic JSON without stack traces or secrets
