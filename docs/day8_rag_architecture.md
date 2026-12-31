# AgriSense AI — Day 8 RAG Architecture

## 1. Pipeline Overview

```text
data/knowledge_base/*.{txt,pdf}
        │
        ▼
backend/rag/document_loader.py     (pypdf + TXT metadata parser, MD5 dedup, empty/corrupt reject)
        │
        ▼
backend/rag/text_splitter.py       (paragraph-aware chunking: 650 chars, 120 overlap, chunk dedup)
        │
        ▼
backend/rag/embeddings.py          (sentence-transformers/all-MiniLM-L6-v2, L2-normalized float32)
        │
        ▼
backend/rag/vector_store.py        (persistent local FAISS IndexFlatIP + metadata.json)
        │
        ▼
backend/rag/retriever.py           (top-k cosine similarity + min_similarity=0.28 gate)
        │
        ▼
backend/rag/answer_generator.py    (transparent extractive_retrieval mode, citations, safety guard)
        │
        ▼
POST /api/v1/assistant/chat        (React /assistant chat page + GET /sources + GET /health)
```

## 2. Why Extractive Retrieval Instead of a Local LLM?
- Local hardware: **Intel Core i3-1000NG4, 8 GB RAM, CPU-only**.
- Running a multi-GB generative LLM locally on CPU would cause severe latency (15–40s+/response) or OOM crashes, violating our ₹0 / local-reliability goals.
- `generation_mode: "extractive_retrieval"` honestly extracts the highest-ranked sentences directly from retrieved verified extension documents, attaches full source citations, refuses to fabricate answers when similarity falls below `0.28`, and avoids inventing pesticide dosages or fertilizer rates.
- An optional generative LLM can be plugged behind `answer_generator.py` later without changing the FastAPI contract or frontend.

## 3. Rebuilding the Index
Whenever you add or update PDFs/TXTs under `data/knowledge_base/`:
```bash
cd /Users/macsolution/Documents/AgriSense-AI
.venv/bin/python scripts/build_rag_index.py
```
The persistent index (`storage/rag_index/index.faiss` and `metadata.json`) is gitignored and rebuilt deterministically from source documents.

## 4. API Endpoints
- `GET /api/v1/assistant/health` — readiness, embedding model, vector store type, generation mode (`extractive_retrieval`), `llm_available: false`, document & chunk counts
- `GET /api/v1/assistant/sources` — lists all indexed documents with publisher, URL, category, access date, and version
- `POST /api/v1/assistant/chat` — accepts `{ question, crop?, location?, conversation_id?, top_k? }`; returns grounded `answer`, `sources`, `insufficient_information`, `generation_mode`, `follow_up_questions`, and `disclaimer`
