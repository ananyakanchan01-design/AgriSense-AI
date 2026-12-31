# AgriSense AI — Day 8 Testing Report

> Executed on `2026-12-30` inside `/Users/macsolution/Documents/AgriSense-AI`.

---

## 1. Test Suite Results
Command: `.venv/bin/pytest -v tests backend/tests`
- **Passed:** `42`
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `4` (1 non-blocking Starlette `httpx` deprecation + 3 FAISS SWIG Python 3.11 import deprecations)

### Breakdown
- **Health & Status (`tests/test_health.py`, `backend/tests/test_api.py`):** Dynamic flags for all 4 modules (`crop_recommendation`, `disease_detection`, `weather_risk_rules`, `rag_assistant`), Swagger `/docs` & `/openapi.json`.
- **Crop Recommendation (`tests/test_models.py`, `backend/tests/test_api.py`):** Real Random Forest inference, unordered-key safety, missing feature rejection, Pydantic bounds, SQLAlchemy persistence.
- **Disease Detection & Grad-CAM (`tests/test_models.py`, `backend/tests/test_api.py`, `backend/tests/test_disease_integration.py`):** Real Colab `mobilenet_v3_small` inference (`Tomato___Bacterial_spot`), real forward/backward Grad-CAM (`features.12`), invalid `target_class_idx=999` → `400`, upload guards (`400`/`415`), ZIP importer validation, class-count mismatch rejection, Colab notebook JSON validity.
- **Weather & Risk Rules (`backend/tests/test_weather.py`):** 10 deterministic tests for geocoding, current weather, 7-day forecast, all 6 risk rules, missing-data skipping, invalid coords (`422`), timeout (`504`), upstream HTTP error (`502`).
- **RAG Pipeline & Assistant API (`backend/tests/test_rag.py`):**
  1. `test_01_txt_loading_metadata_and_deduplication` — PASSED (TXT metadata parsing, duplicate MD5 skip, empty file skip)
  2. `test_02_invalid_pdf_rejected_cleanly` — PASSED (corrupted PDF + blank zero-text PDF rejected)
  3. `test_03_chunking_preserves_metadata_and_dedups` — PASSED (metadata intact, duplicate paragraph filtered)
  4. `test_04_faiss_index_build_save_load_and_retrieve` — PASSED (offline deterministic test embedder, FAISS save/reload, citation match)
  5. `test_05_empty_kb_and_insufficient_info_handling` — PASSED (graceful empty KB + insufficient-info response)
  6. `test_06_assistant_endpoints_real_index_and_validation` — **PASSED against real `all-MiniLM-L6-v2` + FAISS index** (relevant rice soil query cited TNAU; irrelevant quantum physics query returned `insufficient_information: true`; short `"hi"` query rejected `422`)

## 2. Frontend Build Verification
Command: `npm run lint --prefix frontend && npm run build --prefix frontend`
- **TypeScript (`tsc --noEmit`):** **PASSED** (0 errors)
- **Production Bundle (`vite build`):** **PASSED** (`2,284` modules transformed; non-blocking Recharts chunk-size advisory)

## 3. Dependency Verification
- `pip check` → **`No broken requirements found.`**
- `pypdf==5.9.0`, `faiss-cpu==1.9.0.post1`, `sentence-transformers==3.4.1`, `torch==2.2.2`, `torchvision==0.17.2`, `numpy==1.26.4`, `pandas==2.2.3`.
