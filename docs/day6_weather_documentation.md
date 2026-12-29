# AgriSense AI — Day 6 Weather Intelligence Documentation

## 1. Provider & Attribution
- **Provider:** [Open-Meteo](https://open-meteo.com/) (free non-commercial tier, **no API key required**)
- **Forecast API:** `https://api.open-meteo.com/v1/forecast`
- **Geocoding API:** `https://geocoding-api.open-meteo.com/v1/search`
- **Attribution displayed in UI & API responses:** `Weather data by Open-Meteo (https://open-meteo.com/)`

## 2. Backend Endpoints (`/api/v1/weather`)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/weather/geocode?name=Pune&count=8` | Search cities/towns and return real coordinates from Open-Meteo Geocoding API |
| `GET` | `/api/v1/weather/current?latitude=18.52&longitude=73.86` | Current weather variables + WMO condition text + units + cache status |
| `GET` | `/api/v1/weather/forecast?latitude=18.52&longitude=73.86` | 7-day daily forecast (`precipitation_sum` separate from `precipitation_probability_max`) + 48-hour trend points |
| `GET` | `/api/v1/weather/risks?latitude=18.52&longitude=73.86` | Rule-based agricultural weather hazard alerts (`weather_rules_v1`) |
| `GET` | `/api/v1/weather/summary?latitude=18.52&longitude=73.86` | Combined current + 7-day forecast + hourly trends + risk alerts + deduplicated hourly snapshot persistence |

**Validation & Errors:**
- `latitude` ∈ `[-90, 90]`, `longitude` ∈ `[-180, 180]`, `name` length `2–100` (`422` on invalid input)
- Upstream timeout → `HTTP 504 Gateway Timeout`
- Upstream HTTP / JSON / network error → `HTTP 502 Bad Gateway`
- In-memory TTL cache default: `300s` (`WEATHER_CACHE_TTL_SECONDS`)

## 3. Configurable Risk Rules (`backend/app/core/weather_config.py`)

Rule version: **`weather_rules_v1`** — **transparent rule engine, NOT a trained AI model**. All thresholds are preliminary general guidelines (not universal crop-specific agronomic thresholds):

| Category | Rule IDs | Trigger Metric | Moderate | High |
| --- | --- | --- | --- | --- |
| High Temperature | `HIGH_TEMP_MODERATE` / `HIGH_TEMP_EXTREME` | `temperature_2m_max` | `>= 35.0 °C` | `>= 40.0 °C` |
| Low Temperature | `LOW_TEMP_MODERATE` / `LOW_TEMP_FROST_WATCH` | `temperature_2m_min` | `<= 10.0 °C` | `<= 4.0 °C` |
| Heavy Rainfall | `HEAVY_RAIN_MODERATE` / `HEAVY_RAIN_HIGH` | `precipitation_sum` | `>= 20.0 mm/day` | `>= 50.0 mm/day` |
| Dry Spell | `DRY_SPELL_LOW` / `DRY_SPELL_HIGH` | 7-day total `precipitation_sum` | `<= 5.0 mm` (low) | `<= 1.0 mm` (moderate) |
| High Wind | `HIGH_WIND_MODERATE` / `HIGH_WIND_HIGH` | `wind_speed_10m_max` | `>= 30.0 km/h` | `>= 50.0 km/h` |
| High Humidity | `HUMIDITY_FUNGAL_WATCH_MODERATE` / `_HIGH` | `relative_humidity_2m` (+ temp 15–32 °C for high) | `>= 80%` | `>= 90%` & warm |

Missing measurements (`None`) cleanly skip the corresponding rule rather than generating fabricated alerts.

## 4. Database Changes (`backend/app/database/models.py`)
- `saved_farm_locations` (nullable `owner_id`, not exposed publicly before Day 7 auth)
- `weather_snapshots` (unique constraint on `(lat_bucket, lon_bucket, observed_hour)` prevents duplicates on refresh; auto-prunes records older than `WEATHER_SNAPSHOT_RETENTION_DAYS=30`)
- `agricultural_alerts` (FK to `weather_snapshots`, stores rule ID, rule version, severity, period, measured value, unit, explanation)

## 5. Commands
```bash
cd /Users/macsolution/Documents/AgriSense-AI

# Run all 31 tests (including deterministic weather & risk unit tests)
.venv/bin/pytest -v tests backend/tests

# Start backend & frontend
.venv/bin/uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

## 6. Known Limitations
- Preliminary thresholds are general guidelines, not crop-specific validated models (override hook `CROP_RISK_OVERRIDES` is ready for future domain-reviewed rules).
- High-humidity alerts flag weather conditions that *may* favor certain fungal diseases — they do **not** diagnose infection.
- User ownership scoping (`owner_id`) awaits Day 7 JWT authentication; no public saved-location list endpoints are exposed yet.
