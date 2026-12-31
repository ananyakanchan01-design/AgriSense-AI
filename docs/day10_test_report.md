# AgriSense AI — Day 10 Test Report

Date: 2026-12-31

## 1. Backend Test Suite (`pytest`)

Command executed:
```bash
cd /Users/macsolution/Documents/AgriSense-AI && .venv/bin/pytest -v tests backend/tests
```

Actual result:
- **Passed:** `51`
- **Failed:** `0`
- **Skipped:** `0`
- **Errors:** `0`
- **Warnings:** `4` (non-blocking: 1 `StarletteDeprecationWarning` for `httpx` vs `httpx2`; 3 `DeprecationWarning` from SWIG/FAISS builtins `SwigPyPacked`/`SwigPyObject`/`swigvarlink`)
- **Duration:** `111.37s` (`0:01:51`) on Intel Core i3 CPU

### Breakdown by Test File
| Test File | Count | Type | Status |
| --- | ---: | --- | --- |
| `tests/test_health.py` | 3 | Real app / dynamic status | 3 PASS |
| `tests/test_models.py` | 4 | Real crop model + Grad-CAM layers + missing checkpoint check | 4 PASS |
| `tests/test_preprocessing.py` | 3 | Isolated preprocessing & split overlap checks | 3 PASS |
| `backend/tests/test_api.py` | 11 | Real crop/status/metrics/Swagger + upload validation + mocked load failure + Grad-CAM math | 11 PASS |
| `backend/tests/test_dashboard.py` | 4 | Real dashboard summary + isolated empty DB / missing models / weather failure | 4 PASS |
| `backend/tests/test_disease_integration.py` | 5 | Artifact importer validation + notebook structure + crop regression | 5 PASS |
| `backend/tests/test_rag.py` | 6 | Loader/chunker/FAISS unit + real index `/api/v1/assistant/*` tests | 6 PASS |
| `backend/tests/test_security.py` | 5 | Security headers, 429 rate limiter, SQLi parameterization, weak JWT check, env secret scan | 5 PASS |
| `backend/tests/test_weather.py` | 10 | Deterministic fixture unit tests (parsing, risk rules, 502/504 errors) | 10 PASS |

### Fixes Verified
- Replaced deprecated `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT` (previous Day 9 warning eliminated).
- Added 5 new security tests (total grew from `46` on Day 9 to **`51`** on Day 10).

### Observation / Bug Found During Testing
- Integration tests using the default `TestClient(app)` persisted 3 rows into `agrisense_dev.db` (`prediction_logs` grew from `18` to `21` rows during the run). Next step (Day 11): configure a `conftest.py` fixture overriding `DATABASE_URL` / `get_db` to an isolated temporary SQLite database.

## 2. Frontend Checks (`tsc` & `vite build`)

Command executed:
```bash
npm run lint --prefix /Users/macsolution/Documents/AgriSense-AI/frontend && npm run build --prefix /Users/macsolution/Documents/AgriSense-AI/frontend
```

Actual result:
- **`tsc --noEmit` (`npm run lint`):** **PASS** (0 errors)
- **`tsc -b && vite build` (`npm run build`):** **PASS** (`2,286` modules transformed, built in `22.23s`, 0 chunks > `500 kB`)
- **Automated frontend unit/component tests (Vitest/Jest):** Not configured yet in `frontend/package.json`.

## 3. Live End-to-End Smoke Verification

Verified against the running FastAPI server on `http://127.0.0.1:8000` using `curl --noproxy '*'`:

| Endpoint | HTTP Status | Actual Verified Output |
| --- | :---: | --- |
| `GET /api/v1/health` | `200 OK` | `database_connected: true`, `4/4` modules loaded (`disease_detection`, `crop_recommendation`, `weather_risk_rules`, `rag_assistant`), all 5 security headers present |
| `GET /api/v1/models/status` | `200 OK` | `random_forest` (`crop_rec_v1`, 22 classes) & `mobilenet_v3_small` (`disease_v1`, 38 classes, `features.12`, CPU) both `available: true` |
| `GET /api/v1/assistant/health` | `200 OK` | `ready: true`, `all-MiniLM-L6-v2`, `FAISS IndexFlatIP`, `extractive_retrieval`, `llm_available: false`, `6` docs, `29` chunks |
| `GET /api/v1/dashboard/summary` | `200 OK` | `auth_scoping: "not_implemented_dev_mode"`, `total_predictions_in_window: 21`, real latest crop (`rice`, `0.9058`) & disease (`Tomato___Bacterial_spot`, `1.0`), weather honestly reports `location_not_selected` |
| `GET /api/v1/weather/geocode?name=Bengaluru` | `200 OK` | Live Open-Meteo response: `Bengaluru, Karnataka, India` (`12.97194`, `77.59369`, `Asia/Kolkata`) |

*Note: Non-mutating read endpoints were used for the smoke check to avoid adding extra rows to `prediction_logs`.*

## 4. Tests NOT Executed / Not Applicable Yet
- **Authentication, login/logout, protected routes, cross-user data isolation:** **Not applicable yet** — auth is not implemented in the repository.
- **Docker container build & compose runtime check:** **Not executed** — Docker is not installed locally (`which docker` → not found).
- **Frontend browser re-walkthrough after Day 10 code splitting:** Not re-run after lazy-loading edit; Day 5, Day 6, and Day 9 browser E2E walkthroughs passed previously.
