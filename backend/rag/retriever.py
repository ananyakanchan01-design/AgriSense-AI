"""Similarity-based document retriever with relevance threshold gating."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.rag.embeddings import EmbeddingModel
from backend.rag.vector_store import FAISSVectorStore


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    page_number: int | None
    metadata: dict[str, str]
    similarity: float


class KnowledgeRetriever:
    """Retrieves top-k relevant chunks from FAISS while filtering weak matches."""

    def __init__(
        self,
        vector_store: FAISSVectorStore,
        embedder: EmbeddingModel,
        default_top_k: int = 4,
        min_similarity: float = 0.28,
    ) -> None:
        self.vector_store = vector_store
        self.embedder = embedder
        self.default_top_k = default_top_k
        self.min_similarity = min_similarity

    def retrieve(
        self,
        question: str,
        crop: str | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        if not self.vector_store.is_ready:
            return []

        enriched_query = f"{crop}: {question}" if crop else question
        q_vec = self.embedder.embed_query(enriched_query)
        raw_hits: list[tuple[dict[str, Any], float]] = self.vector_store.search(
            q_vec, top_k=top_k or self.default_top_k
        )

        filtered: list[RetrievedChunk] = []
        for chunk, score in raw_hits:
            if score < self.min_similarity:
                continue
            filtered.append(
                RetrievedChunk(
                    chunk_id=str(chunk.get("chunk_id", "")),
                    text=str(chunk.get("text", "")),
                    page_number=chunk.get("page_number"),
                    metadata=dict(chunk.get("metadata", {})),
                    similarity=score,
                )
            )
        return filtered
