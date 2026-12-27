"""Validate, deduplicate, split, and analyze the PlantVillage dataset.

Prevents data leakage by removing exact MD5 duplicate images BEFORE stratified
train/validation/test splitting. Saves reproducible split manifest CSVs, class
mapping JSON, imbalance stats, class distribution chart, and sample image grid.

Optionally exports 224x224 resized RGB copies with `--export-resized`.

Usage:
    .venv/bin/python scripts/preprocess_disease_data.py
    .venv/bin/python scripts/preprocess_disease_data.py --input-dir datasets/raw/plantvillage --export-resized
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.disease_detection.dataset import (
    IMAGE_SIZE,
    SUPPORTED_EXTENSIONS,
    compute_md5,
    validate_image_file,
)

DEFAULT_INPUT_DIR = ROOT_DIR / "datasets" / "raw" / "plantvillage"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "datasets" / "processed" / "plantvillage"
DEFAULT_FIGURES_DIR = ROOT_DIR / "evaluation" / "dataset_figures"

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


def save_disease_charts(
    manifest_df: pd.DataFrame,
    split_counts: dict[str, int],
    figures_dir: Path,
    sample_count: int = 12,
    random_state: int = 42,
) -> list[Path]:
    figures_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Class distribution horizontal bar chart
    counts = manifest_df["label_name"].value_counts().sort_values(ascending=True)
    fig_height = max(5, min(16, len(counts) * 0.35))
    fig, ax = plt.subplots(figsize=(10, fig_height))
    counts.plot(kind="barh", color="#1f6042", ax=ax)
    ax.set_title("PlantVillage — Valid Deduplicated Images per Class")
    ax.set_xlabel("Images")
    ax.set_ylabel("Class")
    plt.tight_layout()
    class_chart = figures_dir / "plantvillage_class_distribution.png"
    fig.savefig(class_chart, dpi=150)
    plt.close(fig)
    saved.append(class_chart)

    # 2. Split sizes chart
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(list(split_counts.keys()), list(split_counts.values()), color=["#184a33", "#287a54", "#65a382"])
    ax.set_title("PlantVillage — Train / Val / Test Split Sizes")
    ax.set_ylabel("Images")
    plt.tight_layout()
    split_chart = figures_dir / "plantvillage_split_sizes.png"
    fig.savefig(split_chart, dpi=150)
    plt.close(fig)
    saved.append(split_chart)

    # 3. Sample image grid (224x224 RGB previews)
    n_samples = min(sample_count, len(manifest_df))
    if n_samples > 0:
        sampled = manifest_df.sample(n=n_samples, random_state=random_state)
        cols = min(4, n_samples)
        rows = int(np.ceil(n_samples / cols))
        fig, axes = plt.subplots(rows, cols, figsize=(cols * 3.2, rows * 3.2))
        axes_arr = np.atleast_1d(axes).flatten()
        for ax in axes_arr:
            ax.axis("off")
        for ax, row in zip(axes_arr, sampled.itertuples(index=False)):
            img_path = Path(str(row.image_path))
            if not img_path.is_absolute():
                img_path = ROOT_DIR / img_path
            with Image.open(img_path) as img:
                resized = img.convert("RGB").resize(IMAGE_SIZE, Image.Resampling.BILINEAR)
                ax.imshow(resized)
            short_label = str(row.label_name).replace("___", "\n")
            ax.set_title(short_label, fontsize=8)
            ax.axis("off")
        fig.suptitle("PlantVillage — Sample Images (224x224 RGB)", fontsize=12)
        plt.tight_layout()
        grid_chart = figures_dir / "plantvillage_sample_grid.png"
        fig.savefig(grid_chart, dpi=150)
        plt.close(fig)
        saved.append(grid_chart)

    return saved


def export_resized_images(df: pd.DataFrame, resized_root: Path, image_size: tuple[int, int]) -> pd.DataFrame:
    """Write resized 224x224 RGB JPEG copies preserving class folders."""
    updated_paths: list[str] = []
    for row in df.itertuples(index=False):
        src = Path(str(row.image_path))
        if not src.is_absolute():
            src = ROOT_DIR / src
        dest_dir = resized_root / str(row.label_name)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / f"{src.stem}_{str(row.md5_hash)[:8]}.jpg"
        if not dest_file.exists():
            with Image.open(src) as img:
                rgb = img.convert("RGB").resize(image_size, Image.Resampling.BILINEAR)
                rgb.save(dest_file, format="JPEG", quality=95)
        try:
            updated_paths.append(str(dest_file.relative_to(ROOT_DIR)))
        except ValueError:
            updated_paths.append(str(dest_file))

    out = df.copy()
    out["image_path"] = updated_paths
    return out


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    figures_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42,
    export_resized: bool = False,
) -> dict[str, object]:
    if not np.isclose(train_ratio + val_ratio + test_ratio, 1.0):
        raise ValueError("train_ratio + val_ratio + test_ratio must equal 1.0")

    pv_root = detect_plantvillage_root(input_dir)
    if pv_root is None:
        raise FileNotFoundError(
            f"PlantVillage directory not found or has fewer than 2 class folders: {input_dir}\n"
            "Run `.venv/bin/python scripts/download_datasets.py --dataset plantvillage` for setup steps."
        )

    class_dirs = sorted([p for p in pv_root.iterdir() if p.is_dir() and not p.name.startswith(".")])
    class_names = [d.name for d in class_dirs]
    label_to_id = {name: idx for idx, name in enumerate(class_names)}
    id_to_label = {idx: name for name, idx in label_to_id.items()}

    records: list[dict[str, object]] = []
    seen_hashes: set[str] = set()
    corrupted_count = 0
    duplicate_count = 0

    logger.info("Scanning %d class folders under %s ...", len(class_dirs), pv_root)
    for class_dir in class_dirs:
        label_name = class_dir.name
        label_id = label_to_id[label_name]
        for file_path in sorted(class_dir.rglob("*")):
            if not file_path.is_file() or file_path.name.startswith("."):
                continue
            if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            ok, err, size, mode = validate_image_file(file_path)
            if not ok:
                corrupted_count += 1
                logger.warning("Skipping corrupted image %s (%s)", file_path, err)
                continue

            md5_hash = compute_md5(file_path)
            if md5_hash in seen_hashes:
                duplicate_count += 1
                continue
            seen_hashes.add(md5_hash)

            try:
                stored_path = str(file_path.relative_to(ROOT_DIR))
            except ValueError:
                stored_path = str(file_path)

            records.append(
                {
                    "image_path": stored_path,
                    "label_name": label_name,
                    "label_id": label_id,
                    "md5_hash": md5_hash,
                    "orig_width": size[0] if size else None,
                    "orig_height": size[1] if size else None,
                    "orig_mode": mode,
                }
            )

    if not records:
        raise ValueError("No valid images found after scanning PlantVillage directory.")

    df = pd.DataFrame(records)
    min_per_class = int(df["label_id"].value_counts().min())
    if min_per_class < 3:
        raise ValueError(
            f"Stratified train/val/test split requires >=3 unique images per class, "
            f"but smallest class has {min_per_class}."
        )

    # Optionally export resized 224x224 RGB copies
    if export_resized:
        resized_root = output_dir / "images_224"
        logger.info("Exporting 224x224 RGB copies to %s ...", resized_root)
        df = export_resized_images(df, resized_root, IMAGE_SIZE)

    # Stratified split using deduplicated manifest
    temp_df, test_df = train_test_split(
        df,
        test_size=test_ratio,
        stratify=df["label_id"],
        random_state=random_state,
    )
    rel_val = val_ratio / (train_ratio + val_ratio)
    train_df, val_df = train_test_split(
        temp_df,
        test_size=rel_val,
        stratify=temp_df["label_id"],
        random_state=random_state,
    )

    # Guarantee zero leakage across splits by MD5 hash
    train_hashes = set(train_df["md5_hash"])
    val_hashes = set(val_df["md5_hash"])
    test_hashes = set(test_df["md5_hash"])
    assert train_hashes.isdisjoint(val_hashes), "Hash overlap between train and val!"
    assert train_hashes.isdisjoint(test_hashes), "Hash overlap between train and test!"
    assert val_hashes.isdisjoint(test_hashes), "Hash overlap between val and test!"

    output_dir.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(output_dir / "train.csv", index=False)
    val_df.to_csv(output_dir / "val.csv", index=False)
    test_df.to_csv(output_dir / "test.csv", index=False)

    (output_dir / "label_mapping.json").write_text(
        json.dumps(
            {
                "label_to_id": label_to_id,
                "id_to_label": {str(k): v for k, v in id_to_label.items()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    class_counts = {str(k): int(v) for k, v in df["label_name"].value_counts().sort_index().items()}
    counts_vals = list(class_counts.values())
    split_counts = {
        "train": int(len(train_df)),
        "val": int(len(val_df)),
        "test": int(len(test_df)),
    }
    summary = {
        "input_dir": str(pv_root),
        "image_size": list(IMAGE_SIZE),
        "exported_resized": export_resized,
        "random_state": random_state,
        "split_ratios": {"train": train_ratio, "val": val_ratio, "test": test_ratio},
        "num_classes": len(class_names),
        "valid_unique_images": int(len(df)),
        "corrupted_skipped": corrupted_count,
        "exact_duplicates_removed": duplicate_count,
        "min_class_count": min(counts_vals),
        "max_class_count": max(counts_vals),
        "imbalance_ratio": round(max(counts_vals) / min(counts_vals), 3),
        "split_counts": split_counts,
        "class_counts": class_counts,
    }
    (output_dir / "split_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    save_disease_charts(df, split_counts, figures_dir, random_state=random_state)
    logger.info("Saved split manifests & metadata to %s", output_dir)
    logger.info("Split counts: %s | Imbalance ratio: %s", split_counts, summary["imbalance_ratio"])
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Preprocess PlantVillage dataset into leakage-free splits.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--test-ratio", type=float, default=0.15)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument(
        "--export-resized",
        action="store_true",
        help="Also save resized 224x224 RGB JPEG copies under processed/plantvillage/images_224/.",
    )
    args = parser.parse_args()

    try:
        run_pipeline(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            figures_dir=args.figures_dir,
            train_ratio=args.train_ratio,
            val_ratio=args.val_ratio,
            test_ratio=args.test_ratio,
            random_state=args.random_state,
            export_resized=args.export_resized,
        )
    except Exception as exc:
        logger.error("PlantVillage preprocessing failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
