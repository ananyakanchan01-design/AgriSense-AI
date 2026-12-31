"""Document loader for PDF and TXT agricultural knowledge base files.

Extracts text, cleans repeated whitespace, preserves metadata (title, publisher,
source URL, category, access date, page number), rejects empty/unreadable files,
and detects exact duplicate documents by MD5 hash.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

SUPPORTED_DOC_EXTENSIONS: frozenset[str] = frozenset({".txt", ".pdf"})


@dataclass
class LoadedPage:
    text: str
    page_number: int | None
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class LoadReport:
    documents_loaded: int = 0
    pages_loaded: int = 0
    skipped_empty_or_unreadable: list[str] = field(default_factory=list)
    skipped_duplicates: list[str] = field(default_factory=list)


def clean_text(raw: str) -> str:
    """Normalize line breaks, strip null bytes, and collapse noisy whitespace."""
    text = raw.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_txt_metadata(content: str, fallback_name: str) -> tuple[dict[str, str], str]:
    """Extract optional key:value header block terminated by `---`."""
    meta = {
        "document_name": fallback_name,
        "title": fallback_name.replace("_", " ").replace(".txt", ""),
        "publisher": "Unspecified",
        "source_url": "",
        "category": "general",
        "access_date": "",
        "document_version": "",
    }
    if "\n---\n" not in content:
        return meta, content

    header, body = content.split("\n---\n", 1)
    for line in header.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        norm_key = key.strip().lower()
        norm_val = val.strip()
        if norm_key == "title" and norm_val:
            meta["title"] = norm_val
        elif norm_key == "publisher" and norm_val:
            meta["publisher"] = norm_val
        elif norm_key in ("source_url", "url") and norm_val:
            meta["source_url"] = norm_val
        elif norm_key in ("category", "topic") and norm_val:
            meta["category"] = norm_val
        elif norm_key == "access_date" and norm_val:
            meta["access_date"] = norm_val
        elif norm_key in ("document_version", "version") and norm_val:
            meta["document_version"] = norm_val
    return meta, body


def _load_txt_file(path: Path) -> list[LoadedPage]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    meta, body = _parse_txt_metadata(raw, path.name)
    cleaned = clean_text(body)
    if not cleaned:
        raise ValueError("TXT file is empty after cleaning.")
    return [LoadedPage(text=cleaned, page_number=1, metadata=meta)]


def _load_pdf_file(path: Path) -> list[LoadedPage]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError("pypdf is required to load PDF files.") from exc

    reader = PdfReader(str(path))
    if not reader.pages:
        raise ValueError("PDF contains zero pages.")

    pdf_title = ""
    if reader.metadata and getattr(reader.metadata, "title", None):
        pdf_title = str(reader.metadata.title).strip()

    pages: list[LoadedPage] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = clean_text(page.extract_text() or "")
        if not extracted:
            continue
        meta = {
            "document_name": path.name,
            "title": pdf_title or path.stem.replace("_", " "),
            "publisher": "Uploaded PDF",
            "source_url": "",
            "category": "general",
            "access_date": "",
            "document_version": "",
        }
        pages.append(LoadedPage(text=extracted, page_number=idx, metadata=meta))

    if not pages:
        raise ValueError("PDF contains no extractable text.")
    return pages


def load_single_document(path: Path) -> list[LoadedPage]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")
    ext = path.suffix.lower()
    if ext == ".txt":
        return _load_txt_file(path)
    if ext == ".pdf":
        return _load_pdf_file(path)
    raise ValueError(f"Unsupported document format '{ext}'. Allowed: .pdf, .txt")


def load_knowledge_base(kb_dir: Path) -> tuple[list[LoadedPage], LoadReport]:
    """Load all valid, non-duplicate PDF/TXT documents in a knowledge-base directory."""
    report = LoadReport()
    if not kb_dir.exists():
        logger.warning("Knowledge-base directory not found: %s", kb_dir)
        return [], report

    all_pages: list[LoadedPage] = []
    seen_hashes: set[str] = set()

    for path in sorted(kb_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.lower() == "readme.md" or path.suffix.lower() not in SUPPORTED_DOC_EXTENSIONS:
            continue

        try:
            pages = load_single_document(path)
            doc_hash = hashlib.md5("\n".join(p.text for p in pages).encode("utf-8")).hexdigest()
            if doc_hash in seen_hashes:
                report.skipped_duplicates.append(path.name)
                logger.info("Skipping duplicate document: %s", path.name)
                continue
            seen_hashes.add(doc_hash)
            all_pages.extend(pages)
            report.documents_loaded += 1
            report.pages_loaded += len(pages)
        except Exception as exc:
            report.skipped_empty_or_unreadable.append(f"{path.name}: {exc}")
            logger.warning("Skipping invalid document %s (%s)", path.name, exc)

    return all_pages, report
