# ------------------------------------------------------------
# AgriSense AI Backend Container (Python 3.11 + FastAPI + ML)
# Note: Needs >=2 GB RAM if serving PyTorch + sentence-transformers together.
# ------------------------------------------------------------
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=production \
    DEBUG=false

WORKDIR /app

# System libraries required by Pillow / SciPy / OpenMP (for FAISS & Torch CPU)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch first to keep image smaller than CUDA wheels
RUN pip install torch==2.2.2 torchvision==0.17.2 --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY backend ./backend
COPY ai_models ./ai_models
COPY data/knowledge_base ./data/knowledge_base
COPY evaluation ./evaluation
COPY scripts ./scripts

# Create non-root runtime user and writable storage dirs
RUN useradd --create-home appuser \
    && mkdir -p /app/storage/uploads /app/storage/gradcam /app/storage/models /app/storage/rag_index \
    && chown -R appuser:appuser /app/storage
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
