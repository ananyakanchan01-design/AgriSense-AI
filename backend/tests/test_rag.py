"""Day 8 tests for document loading, chunking, FAISS retrieval, and Assistant API."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.app.main import app
from backend.rag.answer_generator import generate_grounded_answer
from backend.rag.document_loader import load_knowledge_base, load_single_document
from backend.rag.rag_service import RAGService
from backend.rag.text_splitter import split_pages_into_chunks
from backend.rag.vector_store import FAISSVectorStore


class _DeterministicHashEmbedder:
    """Tiny offline unit-test embedder strictly for isolated pytest fixtures."""

    def __init__(self, dim: int = 32) -> None:
        self.dim = dim
        self.model_name = "unit-test-deterministic"

    def embed_texts(self, texts, normalize: bool = True) -> np.ndarray:
        rows = []
        for t in texts:
            vec = np.zeros(self.dim, dtype=np.float32)
            for word in t.lower().split():
                clean = "".join(ch for ch in word if ch.isalpha())
                if len(clean) >= 3:
                    idx = hash(clean) % self.dim
                    vec[idx] += 1.0
            norm = float(np.linalg.norm(vec))
            if normalize and norm > 0:
                vec /= norm
            rows.append(vec)
        return np.vstack(rows) if rows else np.empty((0, self.dim), dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query], normalize=True)[0]


def test_01_txt_loading_metadata_and_deduplication(tmp_path: Path) -> None:
    doc1 = tmp_path / "a.txt"
    doc2 = tmp_path / "a_copy.txt"
    empty = tmp_path / "empty.txt"
    text = (
        "Title: Rice Soil Guide\n"
        "Publisher: TNAU\n"
        "Source_URL: https://agritech.tnau.ac.in/\n"
        "Category: soil_health\n"
        "---\n"
        "Clay or clay-loam soil with good organic matter is preferred for rice cultivation."
    )
    doc1.write_text(text, encoding="utf-8")
    doc2.write_text(text, encoding="utf-8")
    empty.write_text("   \n\t ", encoding="utf-8")

    pages, report = load_knowledge_base(tmp_path)
    assert report.documents_loaded == 1
    assert len(report.skipped_duplicates) == 1
    assert len(report.skipped_empty_or_unreadable) == 1
    assert pages[0].metadata["title"] == "Rice Soil Guide"
    assert pages[0].metadata["publisher"] == "TNAU"
    assert pages[0].page_number == 1


def test_02_invalid_pdf_rejected_cleanly(tmp_path: Path) -> None:
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not a real pdf")
    with pytest.raises(Exception):
        load_single_document(bad_pdf)

    blank_pdf = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with blank_pdf.open("wb") as fh:
        writer.write(fh)
    with pytest.raises(ValueError, match="no extractable text"):
        load_single_document(blank_pdf)


def test_03_chunking_preserves_metadata_and_dedups(tmp_path: Path) -> None:
    doc = tmp_path / "guide.txt"
    para = "Mulching reduces soil evaporation and suppresses weeds during dry spells."
    doc.write_text(
        f"Title: Mulch Guide\nPublisher: TNAU\n---\n{para}\n\n{para}\n\n"
        "In-situ moisture conservation keeps rainwater inside the root zone effectively.",
        encoding="utf-8",
    )
    pages, _ = load_knowledge_base(tmp_path)
    chunks = split_pages_into_chunks(pages, chunk_size=120, chunk_overlap=20, min_chunk_chars=20)
    assert len(chunks) >= 2
    assert all(c.metadata["title"] == "Mulch Guide" for c in chunks)
    # Exact duplicate paragraph should not appear identically twice
    texts = [c.text for c in chunks]
    assert len(texts) == len(set(texts))


def test_04_faiss_index_build_save_load_and_retrieve(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "rice.txt").write_text(
        "Title: Rice Soil\nPublisher: TNAU\n---\nImprove rice soil health using green manure and farmyard manure compost.",
        encoding="utf-8",
    )
    (kb / "tomato.txt").write_text(
        "Title: Tomato Spots\nPublisher: TNAU\n---\nYellow leaves and brown concentric rings indicate tomato early blight fungus.",
        encoding="utf-8",
    )
    index_dir = tmp_path / "index"
    embedder = _DeterministicHashEmbedder()
    svc = RAGService(kb_dir=kb, index_dir=index_dir, embedder=embedder, min_similarity=0.05)
    report = svc.rebuild_index()
    assert report["documents_loaded"] == 2
    assert report["chunks_indexed"] >= 2

    # Reload into a fresh instance
    reloaded = RAGService(kb_dir=kb, index_dir=index_dir, embedder=embedder, min_similarity=0.05)
    assert reloaded.load_index() is True
    ans, _ = reloaded.ask("How to improve rice soil health with manure?")
    assert not ans.insufficient_information
    assert ans.generation_mode == "extractive_retrieval"
    assert any(s.title == "Rice Soil" for s in ans.sources)


def test_05_empty_kb_and_insufficient_info_handling(tmp_path: Path) -> None:
    empty_kb = tmp_path / "empty_kb"
    empty_kb.mkdir()
    svc = RAGService(kb_dir=empty_kb, index_dir=tmp_path / "idx", embedder=_DeterministicHashEmbedder())
    rep = svc.rebuild_index()
    assert rep["chunks_indexed"] == 0
    assert svc.is_ready is False

    fallback = generate_grounded_answer("Who won the cricket world cup?", chunks=[])
    assert fallback.insufficient_information is True
    assert "does not contain enough information" in fallback.answer.lower()
    assert fallback.sources == []


def test_06_assistant_endpoints_real_index_and_validation() -> None:
    with TestClient(app) as client:
        health = client.get("/api/v1/assistant/health")
        sources = client.get("/api/v1/assistant/sources")
        bad_req = client.post("/api/v1/assistant/chat", json={"question": "hi"})
        assert health.status_code == 200
        assert health.json()["generation_mode"] == "extractive_retrieval"
        assert health.json()["llm_available"] is False
        assert sources.status_code == 200
        assert bad_req.status_code == 422

        if health.json()["ready"]:
            ok = client.post(
                "/api/v1/assistant/chat",
                json={"question": "How can I improve soil health before planting rice?"},
            )
            assert ok.status_code == 200
            body = ok.json()
            assert body["insufficient_information"] is False
            assert len(body["sources"]) >= 1
            assert "tnau" in body["sources"][0]["publisher"].lower()

            irrel = client.post(
                "/api/v1/assistant/chat",
                json={"question": "Explain quantum entanglement teleportation physics equations"},
            )
            assert irrel.status_code == 200
            assert irrel.json()["insufficient_information"] is True
        else:
            resp = client.post(
                "/api/v1/assistant/chat",
                json={"question": "How can I improve soil health before planting rice?"},
            )
            assert resp.status_code == 503
