"""Build or rebuild the persistent local FAISS RAG index from `data/knowledge_base/`.

Usage:
    .venv/bin/python scripts/build_rag_index.py
    .venv/bin/python scripts/build_rag_index.py --chunk-size 650 --chunk-overlap 120
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.rag.rag_service import DEFAULT_INDEX_DIR, DEFAULT_KB_DIR, RAGService

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build AgriSense AI FAISS RAG index.")
    parser.add_argument("--kb-dir", type=Path, default=DEFAULT_KB_DIR)
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--chunk-size", type=int, default=650)
    parser.add_argument("--chunk-overlap", type=int, default=120)
    args = parser.parse_args()

    service = RAGService(kb_dir=args.kb_dir, index_dir=args.index_dir)
    report = service.rebuild_index(chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
    print(json.dumps(report, indent=2))
    return 0 if report["chunks_indexed"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
