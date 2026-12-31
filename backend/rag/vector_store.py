"""Persistent local FAISS vector store (`IndexFlatIP` cosine similarity on L2-norm vectors)."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from backend.rag.text_splitter import TextChunk

logger = logging.getLogger(__name__)


class FAISSVectorStore:
    """Stores FAISS index + chunk metadata side-by-side on disk."""

    def __init__(self, index_dir: Path) -> None:
        self.index_dir = index_dir
        self.index_path = index_dir / "index.faiss"
        self.meta_path = index_dir / "metadata.json"
        self.index: Any | None = None
        self.chunks: list[dict[str, Any]] = []
        self.embedding_model_name: str = ""

    @property
    def is_ready(self) -> bool:
        return self.index is not None and len(self.chunks) > 0

    def build(
        self,
        embeddings: np.ndarray,
        chunks: list[TextChunk],
        embedding_model_name: str,
    ) -> None:
        import faiss

        if len(chunks) == 0 or embeddings.size == 0:
            self.index = None
            self.chunks = []
            self.embedding_model_name = embedding_model_name
            return

        if embeddings.shape[0] != len(chunks):
            raise ValueError(
                f"Embedding count ({embeddings.shape[0]}) does not match chunk count ({len(chunks)})."
            )

        vecs = np.ascontiguousarray(embeddings, dtype=np.float32)
        dim = int(vecs.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(vecs)

        self.index = index
        self.chunks = [asdict(c) for c in chunks]
        self.embedding_model_name = embedding_model_name

    def save(self) -> None:
        import faiss

        self.index_dir.mkdir(parents=True, exist_ok=True)
        if self.index is not None and self.chunks:
            faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(
            json.dumps(
                {
                    "embedding_model_name": self.embedding_model_name,
                    "chunk_count": len(self.chunks),
                    "chunks": self.chunks,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        logger.info("Saved FAISS index (%d chunks) to %s", len(self.chunks), self.index_dir)

    def load(self) -> bool:
        import faiss

        if not self.meta_path.exists():
            return False
        payload = json.loads(self.meta_path.read_text(encoding="utf-8"))
        self.embedding_model_name = str(payload.get("embedding_model_name", ""))
        self.chunks = list(payload.get("chunks", []))
        if not self.chunks or not self.index_path.exists():
            self.index = None
            return False
        self.index = faiss.read_index(str(self.index_path))
        logger.info("Loaded FAISS index (%d chunks) from %s", len(self.chunks), self.index_dir)
        return True

    def search(self, query_vector: np.ndarray, top_k: int = 4) -> list[tuple[dict[str, Any], float]]:
        if not self.is_ready or query_vector.size == 0:
            return []
        k = max(1, min(int(top_k), len(self.chunks)))
        q = np.ascontiguousarray(query_vector.reshape(1, -1), dtype=np.float32)
        scores, indices = self.index.search(q, k)

        hits: list[tuple[dict[str, Any], float]] = []
        for score, idx in zip(scores[0].tolist(), indices[0].tolist()):
            if idx < 0 or idx >= len(self.chunks):
                continue
            hits.append((self.chunks[idx], float(score)))
        return hits
