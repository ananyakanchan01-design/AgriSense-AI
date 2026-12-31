# AgriSense AI — Agricultural Knowledge Base

All documents currently in this directory are structured extension reference summaries grounded in verified public guidance from the **Tamil Nadu Agricultural University (TNAU) Agritech Portal** (`https://agritech.tnau.ac.in/`), accessed on `2026-12-30`.

## Adding Your Own Verified PDFs or TXT Files

1. Place verified `.pdf` or `.txt` files (e.g., official ICAR bulletins, TNAU crop production guides, state university extension PDFs) directly into `data/knowledge_base/`.
2. For `.txt` files, optionally include key-value metadata lines at the top followed by a `---` separator:
   ```text
   Title: Official Guide Title
   Publisher: ICAR / TNAU / State Extension
   Source_URL: https://...
   Category: crop_cultivation
   Access_Date: YYYY-MM-DD
   ---
   Document content begins here...
   ```
3. Rebuild the local FAISS vector index:
   ```bash
   .venv/bin/python scripts/build_rag_index.py
   ```
4. Never add unverified blog posts, fabricated guidelines, or copyrighted material without permission.
