"""High-level RAG service managing index loading, rebuilding, and chat Q&A."""

from __future__ import annotations

import logging
import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.rag.answer_generator import (
    SYSTEM_PROMPT,
    GeneratedAnswer,
    generate_grounded_answer,
)
from backend.rag.document_loader import LoadReport, load_knowledge_base
from backend.rag.embeddings import DEFAULT_EMBEDDING_MODEL, EmbeddingModel
from backend.rag.retriever import KnowledgeRetriever
from backend.rag.text_splitter import split_pages_into_chunks
from backend.rag.vector_store import FAISSVectorStore

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_KB_DIR = ROOT_DIR / "data" / "knowledge_base"
DEFAULT_INDEX_DIR = ROOT_DIR / "storage" / "rag_index"


class RAGService:
    """Thread-safe coordinator for ingestion, FAISS retrieval, and extractive Q&A."""

    def __init__(
        self,
        kb_dir: Path = DEFAULT_KB_DIR,
        index_dir: Path = DEFAULT_INDEX_DIR,
        embedding_model_name: str = DEFAULT_EMBEDDING_MODEL,
        top_k: int = 4,
        min_similarity: float = 0.28,
        embedder: EmbeddingModel | None = None,
    ) -> None:
        self.kb_dir = kb_dir
        self.index_dir = index_dir
        self.embedding_model_name = embedding_model_name
        self.top_k = top_k
        self.min_similarity = min_similarity
        self.embedder = embedder or EmbeddingModel(embedding_model_name)
        self.vector_store = FAISSVectorStore(index_dir=index_dir)
        self.retriever = KnowledgeRetriever(
            vector_store=self.vector_store,
            embedder=self.embedder,
            default_top_k=top_k,
            min_similarity=min_similarity,
        )
        self._lock = threading.Lock()
        self.last_load_error: str | None = None
        # Ephemeral bounded in-memory chat history (non-sensitive; auth pending)
        self._conversations: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
        self._max_conversations = 50

    @property
    def is_ready(self) -> bool:
        return self.vector_store.is_ready

    def load_index(self) -> bool:
        with self._lock:
            try:
                loaded = self.vector_store.load()
                self.last_load_error = None if loaded else "RAG index not built yet."
                return loaded
            except Exception as exc:
                self.last_load_error = f"{type(exc).__name__}: {exc}"
                logger.warning("Failed to load FAISS RAG index: %s", self.last_load_error)
                return False

    def rebuild_index(self, chunk_size: int = 650, chunk_overlap: int = 120) -> dict[str, Any]:
        with self._lock:
            pages, report = load_knowledge_base(self.kb_dir)
            chunks = split_pages_into_chunks(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            if not chunks:
                self.vector_store.build(
                    embeddings=__import__("numpy").empty((0, 0), dtype="float32"),
                    chunks=[],
                    embedding_model_name=self.embedding_model_name,
                )
                self.vector_store.save()
                self.last_load_error = "Knowledge base is empty."
                return self._format_build_report(report, 0)

            vectors = self.embedder.embed_texts([c.text for c in chunks], normalize=True)
            self.vector_store.build(vectors, chunks, self.embedding_model_name)
            self.vector_store.save()
            self.last_load_error = None
            return self._format_build_report(report, len(chunks))

    @staticmethod
    def _format_build_report(report: LoadReport, chunk_count: int) -> dict[str, Any]:
        return {
            "built_at_utc": datetime.now(timezone.utc).isoformat(),
            "documents_loaded": report.documents_loaded,
            "pages_loaded": report.pages_loaded,
            "chunks_indexed": chunk_count,
            "skipped_empty_or_unreadable": report.skipped_empty_or_unreadable,
            "skipped_duplicates": report.skipped_duplicates,
        }

    def list_sources(self) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for chunk in self.vector_store.chunks:
            meta = chunk.get("metadata", {})
            doc_name = str(meta.get("document_name", "unknown"))
            if doc_name in seen:
                continue
            seen[doc_name] = {
                "document_name": doc_name,
                "title": str(meta.get("title", doc_name)),
                "publisher": str(meta.get("publisher", "Unspecified")),
                "source_url": str(meta.get("source_url", "")),
                "category": str(meta.get("category", "general")),
                "access_date": str(meta.get("access_date", "")),
                "document_version": str(meta.get("document_version", "")),
            }
        return sorted(seen.values(), key=lambda x: x["document_name"])

    def health_status(self) -> dict[str, Any]:
        return {
            "ready": self.is_ready,
            "embedding_model": self.vector_store.embedding_model_name or self.embedding_model_name,
            "vector_store": "FAISS IndexFlatIP (local)",
            "generation_mode": "extractive_retrieval",
            "llm_available": False,
            "documents_indexed": len(self.list_sources()),
            "chunks_indexed": len(self.vector_store.chunks),
            "min_similarity": self.min_similarity,
            "top_k": self.top_k,
            "error": self.last_load_error,
            "system_prompt_summary": SYSTEM_PROMPT,
        }

    def ask(
        self,
        question: str,
        crop: str | None = None,
        location: str | None = None,
        conversation_id: str | None = None,
        top_k: int | None = None,
    ) -> tuple[GeneratedAnswer, str]:
        conv_id = conversation_id or str(uuid.uuid4())
        chunks = self.retriever.retrieve(question=question, crop=crop, top_k=top_k)
        result = generate_grounded_answer(
            question=question,
            chunks=chunks,
            crop=crop,
            location=location,
        )

        # Keep bounded ephemeral history (never claims authenticated multi-user isolation)
        with self._lock:
            if conv_id not in self._conversations and len(self._conversations) >= self._max_conversations:
                self._conversations.popitem(last=False)
            history = self._conversations.setdefault(conv_id, [])
            history.append({"role": "user", "content": question})
            history.append({"role": "assistant", "content": result.answer})
            if len(history) > 20:
                del history[:-20]

        return result, conv_id


_rag_service = RAGService()


def get_rag_service() -> RAGService:
    return _rag_service
