# AgriSense AI — Day 9 API Documentation

## Unified Dashboard Endpoint

### `GET /api/v1/dashboard/summary`

Optional query parameters:
- `latitude` (`float`, `-90` to `90`) — must be supplied together with `longitude`
- `longitude` (`float`, `-180` to `180`) — must be supplied together with `latitude`
- `history_limit` (`int`, `1` to `500`, default `100`)

Returns `200 OK` with:
- `auth_scoping`: `"not_implemented_dev_mode"` + explicit `auth_notice`
- `models` & `models_loaded`: live status flags for all 4 modules
- `metrics_snapshot`: real held-out test metrics from `evaluation/`
- `total_predictions_in_window`, `latest_crop_prediction`, `latest_disease_prediction`
- `crop_distribution`, `disease_distribution`, `activity_by_date`, `recent_activity`
- `weather`: `{ available, status, current, daily, alerts, overall_severity, rule_version, attribution, error }`
- `assistant`: `{ available, generation_mode, llm_available, documents_indexed, chunks_indexed, error }`

Validation:
- Supplying only `latitude` or only `longitude` → `HTTP 422`
- Out-of-bounds coordinates → `HTTP 422`

### Example
```bash
curl "http://127.0.0.1:8000/api/v1/dashboard/summary"
curl "http://127.0.0.1:8000/api/v1/dashboard/summary?latitude=18.5196&longitude=73.8554"
```

## Existing Endpoints Preserved
- `GET /health`, `GET /api/v1/health`
- `GET /api/v1/models/status`, `GET /api/v1/models/metrics`
- `POST /api/v1/crop/recommend`
- `POST /api/v1/disease/predict`, `POST /api/v1/disease/explain`
- `GET /api/v1/weather/{geocode,current,forecast,risks,summary}`
- `GET /api/v1/assistant/{health,sources}`, `POST /api/v1/assistant/chat`
- `GET /api/v1/predictions/history`
