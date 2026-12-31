# AgriSense AI — Day 10 Performance Report

Date: 2026-12-31  
Hardware: macOS 15.7.5 (`x86_64`), Intel Core i3-1000NG4 (4 logical cores), 8 GB RAM, CPU-only (no GPU).  
All metrics below were **actually measured** locally — no synthetic or estimated improvements are claimed.

## 1. Machine Learning & RAG Runtime Measurements

Measured using Python 3.11 (`.venv`) against real local artifacts in a single process benchmark (`task-650`):

| Component | Artifact Size | Load Time | Inference / Query Latency | Notes |
| --- | ---: | ---: | ---: | --- |
| Crop Recommendation (`random_forest`, `crop_rec_v1`) | `2.61 MB` (`best_model.joblib`) | `737.9 ms` | `40.36 ms` (avg of 20 calls) | scikit-learn Random Forest, 22 classes |
| Disease Detection (`mobilenet_v3_small`, `disease_v1`) | `6.07 MB` (`best_model.pt`) | `11,944.1 ms` | `47.19 ms` (avg of 5 CPU calls) | PyTorch CPU inference, 38 classes (Colab CUDA eval was `2.7882 ms/img`) |
| RAG Index (`all-MiniLM-L6-v2` + FAISS `IndexFlatIP`) | `43.5 KB` (`index.faiss` + `29 KB` `metadata.json`) | `255.7 ms` | `19.81 ms` (avg of 3 queries) | 29 chunks from 6 TNAU documents |
| **Combined process peak RSS** | — | — | **`443.8 MB`** | ML models loaded together **before** FastAPI/Uvicorn/request overhead |

### Key Takeaways
- Loading all ML models once at FastAPI startup via singleton `ModelRegistry` prevents paying the `~11.9 s` PyTorch load cost per request.
- Because `peak_rss_mb` reaches `443.8 MB` for the ML/RAG artifacts alone (before Python/FastAPI worker overhead, image buffers, and concurrent requests), **512 MB free-tier hosts (such as Render Free) are very likely to OOM** when running all modules together.
- On-disk storage footprint of active models + RAG index + dev SQLite DB (`agrisense_dev.db`: `84 KB`) is under `15 MB` total (excluding `PlantVillage` raw data and downloaded Hugging Face model cache).

## 2. Backend Optimization Practices Verified
- **Singleton model loading:** `backend/app/ml/model_loader.py` loads `crop_recommendation` and `disease_detection` once during FastAPI `lifespan` startup; `rag_service.load_index()` loads FAISS index once.
- **Weather caching:** Open-Meteo responses are cached in memory (`WEATHER_CACHE_TTL_SECONDS=300`) and deduplicated in `weather_snapshots` via unique constraint `(lat_bucket, lon_bucket, observed_hour)`.
- **Upstream timeouts:** Open-Meteo HTTP client uses configurable `WEATHER_TIMEOUT_SECONDS=10.0`.
- **Database indexing:** `prediction_logs` indexes `id`, `module`, `created_at`; `weather_snapshots` indexes `owner_id`, `lat_bucket`, `lon_bucket`, `observed_hour`, `retrieved_at`; `agricultural_alerts` indexes `snapshot_id`, `owner_id`, `severity`, `created_at`.
- **Non-blocking fault isolation:** `GET /api/v1/dashboard/summary` isolates module failures independently so a slow/unavailable optional dependency does not break the entire dashboard.

## 3. Frontend Bundle Optimization (Before vs. After)

Optimization applied in Day 10:
- Converted all 8 route pages in `frontend/src/App.tsx` to `React.lazy()` + `<Suspense fallback={<PageLoader />}>`.
- Added Rollup `manualChunks` in `frontend/vite.config.ts` (`vendor-react`, `vendor-recharts`, `vendor-icons`).

| Metric | Before (Day 9 baseline) | After (Day 10 optimized) | Change |
| --- | ---: | ---: | ---: |
| Entry JS chunk (raw) | `912.33 kB` (`index-QQ74uToE.js`) | `290.03 kB` (`index-DrzcWTYa.js`) | **-622.30 kB (-68.2%)** |
| Entry JS chunk (gzip) | `270.01 kB` | `94.83 kB` | **-175.18 kB (-64.9%)** |
| Largest single chunk (raw) | `912.33 kB` (over 500 kB warning) | `475.34 kB` (`vendor-recharts`) | **-436.99 kB (-47.9%)** |
| CSS bundle | `34.53 kB` (`7.02 kB` gzip) | `34.53 kB` (`7.02 kB` gzip) | `0` (unchanged) |
| Modules transformed | `2,285` | `2,286` | `+1` |
| Build duration | `10.98 s` | `22.23 s` | `+11.25 s` (chunk splitting overhead) |

### Post-Optimization Chunks (`vite build`)
| Chunk | Raw Size | Gzip Size |
| --- | ---: | ---: |
| `dist/index.html` | `0.64 kB` | `0.37 kB` |
| `dist/assets/index-BGy22YmT.css` | `34.53 kB` | `7.02 kB` |
| `dist/assets/index-DrzcWTYa.js` | `290.03 kB` | `94.83 kB` |
| `dist/assets/vendor-recharts-DMGrcI5s.js` | `475.34 kB` | `135.94 kB` |
| `dist/assets/vendor-react-D6NlqZCp.js` | `52.39 kB` | `18.43 kB` |
| `dist/assets/vendor-icons-0rsxT1T6.js` | `16.24 kB` | `3.82 kB` |
| `dist/assets/WeatherPage-BAL5G_uS.js` | `17.34 kB` | `5.04 kB` |
| `dist/assets/Dashboard-_Ua-dr8S.js` | `17.16 kB` | `4.60 kB` |
| `dist/assets/ModelPerformance-BNXfVcoc.js` | `10.31 kB` | `3.29 kB` |
| `dist/assets/DiseaseDetection-Bn8CwC5Y.js` | `9.43 kB` | `3.17 kB` |
| `dist/assets/CropRecommendation-RdFqlnIo.js` | `9.03 kB` | `3.29 kB` |
| `dist/assets/AssistantPage-DPcKcNUe.js` | `7.51 kB` | `2.81 kB` |
| `dist/assets/PredictionHistory-BWn61ic2.js` | `4.88 kB` | `1.84 kB` |
| `dist/assets/Settings-nt-fWE7f.js` | `4.81 kB` | `1.39 kB` |
| `dist/assets/StatusBadge-COpWM3R_.js` | `0.80 kB` | `0.40 kB` |
| `dist/assets/models-DarNOafL.js` | `0.22 kB` | `0.15 kB` |

*Note: All chunks are now under Vite's 500 kB raw size threshold. Separate `vendor-*` chunks improve long-term browser caching across application releases.*

## 4. Remaining Optimization Opportunities
- Paginate `GET /api/v1/predictions/history` if record volume grows large (currently accepts `limit` query param).
- Consider lazy-loading `recharts` only on pages containing charts (`Dashboard`, `WeatherPage`, `ModelPerformance`) via dynamic import inside chart wrappers if first-paint JS needs further trimming.
- Move rate limiter to Redis if deploying multiple backend replicas.
- Pre-cache `all-MiniLM-L6-v2` weights inside the Docker image during build to avoid slow cold-start downloads.
