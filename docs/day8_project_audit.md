# AgriSense AI — Day 8 Project Audit (Pre-RAG Assistant)

> Inspected empirically on `2026-12-30` in `/Users/macsolution/Documents/AgriSense-AI` (commit `b46888d`).

---

## 1. Completion Status (Days 1–7)

| Feature | Status | Empirical Evidence |
| --- | --- | --- |
| Day 1–5 Scaffold, Frontend & API | **PASS** | React 19 + Vite 6 + TS + Tailwind v4 + Recharts (`2,282` modules build cleanly, 0 errors); FastAPI modular architecture live. |
| Crop Recommendation Model & API | **PASS** | `random_forest` (`crop_rec_v1`, 22 classes, test macro F1 `0.9939`) loaded at startup; `POST /api/v1/crop/recommend` & DB history verified. |
| Disease Detection Model & API | **PASS** | Real Colab CUDA-trained `mobilenet_v3_small` (`disease_v1`, 38 classes, **99.85% test acc / 99.77% macro F1** on 8,143 images) loaded on CPU; live `POST /api/v1/disease/predict` verified (`154.96 ms`). |
| Grad-CAM Explainability | **PASS** | Real forward/backward hooks (`features.12`), live `POST /api/v1/disease/explain` verified (`317,544`-char base64 PNG overlay) and 4 Colab examples saved. |
| Weather APIs & Risk Alerts | **PASS** | 5 Open-Meteo endpoints live (`/geocode`, `/current`, `/forecast`, `/risks`, `/summary`), `weather_rules_v1`, `/weather` UI E2E verified. |
| Authentication & User-Specific History | **NOT IMPLEMENTED** | Planned as separate milestone; `prediction_logs` and `saved_farm_locations` have nullable `owner_id`. Assistant will **not** claim conversations are private per authenticated user until JWT auth is added. |
| Dependency Health (`pip check`) | **PASS** | Fixed NumPy/Pandas mismatch (`numpy==1.26.4`, `pandas==2.2.3`) for Intel macOS `torch==2.2.2` + `torchvision==0.17.2`. |
| RAG / Knowledge Base | **NOT FOUND** | No `data/knowledge_base/`, `backend/rag/`, or `/api/v1/assistant/*` routes exist yet; `rag_assistant` health flag is currently `False`. |

## 2. Day 8 Engineering Decisions

- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (open-source, ₹0, L2-normalized cosine similarity via FAISS `IndexFlatIP`).
- **Answer Generation:** Local LLM on an 8 GB Intel Core i3 CPU laptop would be too slow and memory-heavy; implement an honest, transparent **extractive / retrieval-grounded fallback** (`generation_mode: "extractive_retrieval"`), explicitly citing source title, publisher, URL, and page/section, and never pretending an LLM generated the response.
- **Knowledge Base:** Curated summaries compiled strictly from verified **TNAU Agritech Portal** search outputs accessed on `2026-12-30` (with exact publisher, portal URL, topic, and access date recorded in document metadata & `docs/day8_knowledge_sources.md`), plus clean manual PDF/TXT ingestion instructions for adding full ICAR/TNAU PDFs.
- **Zero Auth Pretense:** Because authentication is not implemented yet, conversation history is optional and stored ephemerally in memory (non-sensitive Q&A only) rather than falsely claiming per-user DB isolation.
