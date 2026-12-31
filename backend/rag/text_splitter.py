"""Paragraph- and sentence-aware text chunker with metadata & duplicate filtering."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from backend.rag.document_loader import LoadedPage


@dataclass
class TextChunk:
    chunk_id: str
    text: str
    page_number: int | None
    metadata: dict[str, str] = field(default_factory=dict)


def split_pages_into_chunks(
    pages: list[LoadedPage],
    chunk_size: int = 650,
    chunk_overlap: int = 120,
    min_chunk_chars: int = 40,
) -> list[TextChunk]:
    """Split LoadedPage objects into overlapping meaningful chunks and deduplicate."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

    chunks: list[TextChunk] = []
    seen_chunk_hashes: set[str] = set()

    for page in pages:
        paragraphs = [p.strip() for p in page.text.split("\n\n") if p.strip()]
        buffer = ""

        def _flush(candidate: str) -> None:
            norm = " ".join(candidate.split())
            if len(norm) < min_chunk_chars:
                return
            chash = hashlib.md5(norm.lower().encode("utf-8")).hexdigest()
            if chash in seen_chunk_hashes:
                return
            seen_chunk_hashes.add(chash)
            cid = f"{page.metadata.get('document_name', 'doc')}_p{page.page_number or 0}_{len(chunks)}"
            chunks.append(
                TextChunk(
                    chunk_id=cid,
                    text=norm,
                    page_number=page.page_number,
                    metadata=dict(page.metadata),
                )
            )

        for para in paragraphs:
            if len(para) > chunk_size:
                # Flush current buffer first, then slice long paragraph with overlap
                if buffer:
                    _flush(buffer)
                    buffer = ""
                start = 0
                while start < len(para):
                    end = min(len(para), start + chunk_size)
                    piece = para[start:end]
                    if end < len(para):
                        last_space = piece.rfind(" ")
                        if last_space > chunk_size // 2:
                            piece = piece[:last_space]
                            end = start + last_space
                    _flush(piece)
                    if end >= len(para):
                        break
                    start = max(end - chunk_overlap, start + 1)
                continue

            if not buffer:
                buffer = para
            elif len(buffer) + 2 + len(para) <= chunk_size:
                buffer = f"{buffer}\n\n{para}"
            else:
                _flush(buffer)
                overlap_tail = buffer[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
                buffer = f"{overlap_tail}\n\n{para}".strip() if overlap_tail else para

        if buffer:
            _flush(buffer)

    return chunks
