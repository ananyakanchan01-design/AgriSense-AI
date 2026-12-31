"""Open-source Sentence Transformers embedding wrapper (L2-normalized vectors)."""

from __future__ import annotations

import logging
from typing import Sequence

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class EmbeddingModel:
    """Lazy-loading wrapper around `sentence-transformers` with L2 normalization."""

    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self._model = None

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is not installed. "
                "Install it with `.venv/bin/pip install sentence-transformers`."
            ) from exc

        logger.info("Loading embedding model: %s", self.model_name)
        self._model = SentenceTransformer(self.model_name)

    def embed_texts(self, texts: Sequence[str], normalize: bool = True) -> np.ndarray:
        """Encode a sequence of texts into float32 vectors of shape (N, D)."""
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        self._ensure_loaded()
        vectors = self._model.encode(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=normalize,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        arr = self.embed_texts([query], normalize=True)
        return arr[0] if len(arr) else np.empty((0,), dtype=np.float32)
