"""Inspect real AgriSense AI datasets and generate truthful summary reports.

Never fabricates statistics. If a dataset is absent, the report clearly records it
as NOT PRESENT along with the exact steps to acquire it.

Usage:
    .venv/bin/python scripts/inspect_datasets.py
    .venv/bin/python scripts/inspect_datasets.py --crop-csv datasets/raw/Crop_recommendation.csv
    .venv/bin/python scripts/inspect_datasets.py --plantvillage-dir datasets/raw/plantvillage --check-ahash
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.crop_recommendation.preprocessing import FEATURE_COLUMNS, TARGET_COLUMN
from ai_models.disease_detection.dataset import (
    SUPPORTED_EXTENSIONS,
    compute_ahash,
    compute_md5,
    validate_image_file,
)

DEFAULT_CROP_CSV = ROOT_DIR / "datasets" / "raw" / "Crop_recommendation.csv"
DEFAULT_PV_DIR = ROOT_DIR / "datasets" / "raw" / "plantvillage"
REPORT_MD = ROOT_DIR / "evaluation" / "dataset_report.md"
REPORT_JSON = ROOT_DIR / "evaluation" / "dataset_summary.json"

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def detect_plantvillage_root(base_dir: Path) -> Path | None:
    if not base_dir.exists():
        return None
    for candidate in (base_dir / "raw" / "color", base_dir / "color", base_dir):
        if candidate.exists():
            subdirs = [p for p in candidate.iterdir() if p.is_dir() and not p.name.startswith(".")]
            if len(subdirs) >= 2:
                return candidate
    return None


def inspect_crop_dataset(csv_path: Path) -> dict[str, Any]:
    if not csv_path.exists():
        logger.warning("Crop Recommendation dataset not found at %s", csv_path)
        return {"present": False, "path": str(csv_path)}

    df = pd.read_csv(csv_path)
    missing_values = {col: int(df[col].isna().sum()) for col in df.columns}
    dtypes = {col: str(dtype) for col, dtype in df.dtypes.items()}
    exact_duplicates = int(df.duplicated().sum())

    numeric_cols = [c for c in FEATURE_COLUMNS if c in df.columns]
    numeric_summary: dict[str, dict[str, float]] = {}
    for col in numeric_cols:
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if not series.empty:
            numeric_summary[col] = {
                "min": round(float(series.min()), 4),
                "mean": round(float(series.mean()), 4),
                "median": round(float(series.median()), 4),
                "std": round(float(series.std(ddof=1)), 4) if len(series) > 1 else 0.0,
                "max": round(float(series.max()), 4),
            }

    class_counts: dict[str, int] = {}
    if TARGET_COLUMN in df.columns:
        class_counts = {
            str(k): int(v) for k, v in df[TARGET_COLUMN].value_counts().sort_index().items()
        }

    return {
        "present": True,
        "path": str(csv_path.relative_to(ROOT_DIR) if csv_path.is_relative_to(ROOT_DIR) else csv_path),
        "rows": int(len(df)),
        "columns": list(df.columns),
        "dtypes": dtypes,
        "target_column": TARGET_COLUMN if TARGET_COLUMN in df.columns else None,
        "feature_columns": numeric_cols,
        "missing_values": missing_values,
        "duplicate_rows": exact_duplicates,
        "num_classes": len(class_counts),
        "class_counts": class_counts,
        "numeric_summary": numeric_summary,
    }


def inspect_plantvillage_dataset(base_dir: Path, check_ahash: bool = False) -> dict[str, Any]:
    pv_root = detect_plantvillage_root(base_dir)
    if pv_root is None:
        logger.warning("PlantVillage dataset directory not found or empty at %s", base_dir)
        return {"present": False, "path": str(base_dir)}

    class_dirs = sorted([p for p in pv_root.iterdir() if p.is_dir() and not p.name.startswith(".")])
    class_counts: dict[str, int] = {}
    corrupted: list[dict[str, str]] = []
    md5_seen: dict[str, list[str]] = defaultdict(list)
    ahash_seen: dict[str, list[str]] = defaultdict(list)
    size_counter: Counter[str] = Counter()
    mode_counter: Counter[str] = Counter()
    non_image_files = 0
    total_images = 0

    for class_dir in class_dirs:
        valid_in_class = 0
        for file_path in sorted(class_dir.rglob("*")):
            if not file_path.is_file() or file_path.name.startswith("."):
                continue
            if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                non_image_files += 1
                continue

            total_images += 1
            ok, err, size, mode = validate_image_file(file_path)
            rel_str = str(file_path.relative_to(pv_root))
            if not ok:
                corrupted.append({"file": rel_str, "error": err or "unknown error"})
                continue

            valid_in_class += 1
            if size is not None:
                size_counter[f"{size[0]}x{size[1]}"] += 1
            if mode is not None:
                mode_counter[mode] += 1

            md5_seen[compute_md5(file_path)].append(rel_str)
            if check_ahash:
                try:
                    ahash_seen[compute_ahash(file_path)].append(rel_str)
                except Exception:
                    pass

        class_counts[class_dir.name] = valid_in_class

    exact_duplicate_groups = [paths for paths in md5_seen.values() if len(paths) > 1]
    exact_duplicate_extra_files = sum(len(g) - 1 for g in exact_duplicate_groups)
    near_duplicate_groups = [paths for paths in ahash_seen.values() if len(paths) > 1] if check_ahash else []
    near_duplicate_extra_files = sum(len(g) - 1 for g in near_duplicate_groups) if check_ahash else 0

    counts = [v for v in class_counts.values() if v > 0]
    imbalance_ratio = round(max(counts) / min(counts), 3) if counts and min(counts) > 0 else None

    return {
        "present": True,
        "path": str(pv_root.relative_to(ROOT_DIR) if pv_root.is_relative_to(ROOT_DIR) else pv_root),
        "num_classes": len(class_dirs),
        "total_image_files": total_images,
        "valid_images": total_images - len(corrupted),
        "corrupted_images_count": len(corrupted),
        "corrupted_examples": corrupted[:20],
        "non_image_files_skipped": non_image_files,
        "exact_duplicate_groups": len(exact_duplicate_groups),
        "exact_duplicate_extra_files": exact_duplicate_extra_files,
        "ahash_checked": check_ahash,
        "near_duplicate_groups": len(near_duplicate_groups) if check_ahash else None,
        "near_duplicate_extra_files": near_duplicate_extra_files if check_ahash else None,
        "image_modes": dict(mode_counter.most_common(10)),
        "top_resolutions": dict(size_counter.most_common(10)),
        "min_class_count": min(counts) if counts else 0,
        "max_class_count": max(counts) if counts else 0,
        "imbalance_ratio": imbalance_ratio,
        "class_counts": class_counts,
    }


def render_markdown_report(summary: dict[str, Any]) -> str:
    lines: list[str] = [
        "# AgriSense AI — Dataset Inspection Report",
        "",
        f"> Generated UTC: `{summary['generated_at']}`  ",
        "> All metrics in this file are generated strictly from real files on disk. No values are fabricated.",
        "",
        "---",
        "",
        "## 1. Crop Recommendation Dataset",
        "",
    ]

    crop = summary["crop_recommendation"]
    if not crop["present"]:
        lines.extend(
            [
                "**Status:** `NOT PRESENT`",
                "",
                f"Expected file: `{crop['path']}`",
                "",
                "To populate this section:",
                "1. Download https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset",
                "2. Unzip and place `Crop_recommendation.csv` at `datasets/raw/Crop_recommendation.csv`",
                "3. Run `.venv/bin/python scripts/inspect_datasets.py`",
                "4. Run `.venv/bin/python scripts/preprocess_crop_data.py`",
                "",
            ]
        )
    else:
        lines.extend(
            [
                f"**Status:** `READY` (`{crop['path']}`)",
                "",
                f"- **Rows:** {crop['rows']}",
                f"- **Columns:** {', '.join(f'`{c}`' for c in crop['columns'])}",
                f"- **Input features:** {', '.join(f'`{c}`' for c in crop['feature_columns'])}",
                f"- **Target column:** `{crop['target_column']}`",
                f"- **Classes:** {crop['num_classes']}",
                f"- **Exact duplicate rows:** {crop['duplicate_rows']}",
                "",
                "### Missing Values & Data Types",
                "",
                "| Column | Dtype | Missing |",
                "| --- | --- | --- |",
            ]
        )
        for col in crop["columns"]:
            lines.append(f"| `{col}` | `{crop['dtypes'][col]}` | {crop['missing_values'][col]} |")
        lines.extend(
            [
                "",
                "### Numerical Feature Summary",
                "",
                "| Feature | Min | Mean | Median | Std | Max |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for feat, stats in crop["numeric_summary"].items():
            lines.append(
                f"| `{feat}` | {stats['min']} | {stats['mean']} | {stats['median']} | {stats['std']} | {stats['max']} |"
            )
        lines.extend(
            [
                "",
                "### Class Distribution",
                "",
                "| Crop | Count |",
                "| --- | --- |",
            ]
        )
        for cls_name, cnt in crop["class_counts"].items():
            lines.append(f"| `{cls_name}` | {cnt} |")
        lines.append("")

    lines.extend(["---", "", "## 2. PlantVillage Disease Detection Dataset", ""])
    pv = summary["plantvillage"]
    if not pv["present"]:
        lines.extend(
            [
                "**Status:** `NOT PRESENT`",
                "",
                f"Expected directory: `{pv['path']}` (with class subfolders containing leaf images)",
                "",
                "To populate this section:",
                "- Run `.venv/bin/python scripts/download_datasets.py --dataset plantvillage --plantvillage-source github-sparse`",
                "- Or run preprocessing directly inside Google Colab (recommended for CNN GPU training).",
                "- Then run `.venv/bin/python scripts/inspect_datasets.py --check-ahash`",
                "",
            ]
        )
    else:
        lines.extend(
            [
                f"**Status:** `READY` (`{pv['path']}`)",
                "",
                f"- **Classes:** {pv['num_classes']}",
                f"- **Total image files:** {pv['total_image_files']}",
                f"- **Valid readable images:** {pv['valid_images']}",
                f"- **Corrupted/unreadable images:** {pv['corrupted_images_count']}",
                f"- **Non-image files skipped:** {pv['non_image_files_skipped']}",
                f"- **Exact duplicate groups (MD5):** {pv['exact_duplicate_groups']} ({pv['exact_duplicate_extra_files']} extra copies)",
                f"- **Near-duplicate groups (aHash):** {pv['near_duplicate_groups'] if pv['ahash_checked'] else 'not checked (pass --check-ahash)'}",
                f"- **Min / Max class count:** {pv['min_class_count']} / {pv['max_class_count']}",
                f"- **Imbalance ratio (max/min):** {pv['imbalance_ratio']}",
                f"- **Image modes:** `{pv['image_modes']}`",
                f"- **Top resolutions:** `{pv['top_resolutions']}`",
                "",
                "### Class Distribution",
                "",
                "| Class | Valid Images |",
                "| --- | --- |",
            ]
        )
        for cls_name, cnt in pv["class_counts"].items():
            lines.append(f"| `{cls_name}` | {cnt} |")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## 3. Dataset Caveats & Notes",
            "",
            "- **Crop Recommendation:** Benchmark dataset is relatively small and balanced; accuracy should be framed as an experimental decision-support prototype, not agronomic field proof.",
            "- **PlantVillage:** Controlled lab/plain-background leaf images do not equal real farm conditions. Real-world field evaluation should be conducted separately using PlantDoc (with explicit class mapping).",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect raw AgriSense AI datasets.")
    parser.add_argument("--crop-csv", type=Path, default=DEFAULT_CROP_CSV)
    parser.add_argument("--plantvillage-dir", type=Path, default=DEFAULT_PV_DIR)
    parser.add_argument("--check-ahash", action="store_true", help="Also detect perceptual near-duplicates (slower).")
    args = parser.parse_args()

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "crop_recommendation": inspect_crop_dataset(args.crop_csv),
        "plantvillage": inspect_plantvillage_dataset(args.plantvillage_dir, check_ahash=args.check_ahash),
    }

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    REPORT_MD.write_text(render_markdown_report(summary), encoding="utf-8")

    logger.info("Saved dataset summary JSON to %s", REPORT_JSON)
    logger.info("Saved dataset report Markdown to %s", REPORT_MD)
    return 0


if __name__ == "__main__":
    sys.exit(main())
