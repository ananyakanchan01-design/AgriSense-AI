# AgriSense AI — Day 6 Project Audit (Pre-Weather Intelligence)

> Inspected on `2026-12-29` in `/Users/macsolution/Documents/AgriSense-AI` (clean working tree at commit `39a90a8`).

---

## 1. Existing Stack Snapshot

| Area | Status | Findings |
| --- | --- | --- |
| Backend architecture | **PASS** | Modular FastAPI (`api/routes/`, `core/`, `database/`, `ml/`, `schemas/`, `services/`, `utils/`). `httpx` already installed for async Open-Meteo calls. |
| Weather configuration | **PARTIAL** | `config.py` and `.env.example` already define `WEATHER_API_URL` and `WEATHER_ARCHIVE_URL`, but lack `WEATHER_GEOCODING_URL`, timeout, cache TTL, and configurable risk thresholds. |
| Database configuration | **PASS** | SQLAlchemy 2 with SQLite dev default (`agrisense_dev.db`), auto-created in FastAPI `lifespan`. Only `prediction_logs` table exists today. |
| Authentication & ownership | **NOT IMPLEMENTED** | Planned for Day 7. Therefore Day 6 adds nullable `owner_id` columns on `saved_farm_locations`, `weather_snapshots`, and `agricultural_alerts` **without** exposing private user records publicly. |
| Frontend architecture | **PASS** | React 19 + Vite 6 + TypeScript + Tailwind v4 + React Router v7 + Axios + Recharts + Lucide Icons. Clean `AppLayout` sidebar, `src/api/client.ts` with `parseApiError`, `MetricCard`, `StatusBadge`, `StateBanner`. |
| Existing tests | **PASS** | `tests/` (10 tests) + `backend/tests/test_api.py` (11 tests) = 21 passing tests on Day 5. |
| `models_loaded` health flag | **PARTIAL** | `ModelRegistry.models_loaded_flags()` hardcodes `"weather_risk_rules": False`. Update dynamically once the Day 6 weather risk engine is live. |

## 2. Day 6 Design Decisions

1. **Zero fabricated weather data or coordinates:** All geocoding, current weather, and 7-day forecast values come strictly from Open-Meteo (`https://api.open-meteo.com/v1/forecast` and `https://geocoding-api.open-meteo.com/v1/search`). No API key required; attribution link displayed prominently.
2. **Async `httpx` + in-memory TTL cache + deduplicated DB snapshots:** Avoids hammering Open-Meteo on refreshes and keeps latency snappy.
3. **Configurable, transparent, non-AI risk engine:** Thresholds live in `backend/app/core/weather_config.py` with explicit rule IDs, rule version (`weather_rules_v1`), preliminary-threshold disclaimers, missing-data skipping (never fires alerts when measurements are `None`), and future crop-specific override hooks.
4. **Precipitation probability ≠ rainfall amount:** Tracked and displayed separately everywhere.
5. **Auth-safe database design:** Add `SavedFarmLocation`, `WeatherSnapshot`, and `AgriculturalAlert` tables with nullable `owner_id` ready for Day 7 JWT ownership scoping; do **not** expose any private saved-location list endpoints publicly before auth exists.
6. **Frontend additions without disturbing working pages:** Add `/weather` route (`WeatherPage.tsx`) + `src/services/weatherService.ts`, `src/types/weather.ts`, `src/hooks/useWeather.ts`, `src/components/weather/*`, and sidebar link — preserving every existing Day 5 page untouched (only updating Dashboard's Day 6 card badge to link cleanly to Weather!).
