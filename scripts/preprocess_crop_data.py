"""Preprocess the Crop Recommendation dataset and generate EDA charts + split artifacts.

Usage:
    .venv/bin/python scripts/preprocess_crop_data.py
    .venv/bin/python scripts/preprocess_crop_data.py --input datasets/raw/Crop_recommendation.csv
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

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.crop_recommendation.preprocessing import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    CropPreprocessor,
)

DEFAULT_INPUT = ROOT_DIR / "datasets" / "raw" / "Crop_recommendation.csv"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "datasets" / "processed" / "crop_recommendation"
DEFAULT_ARTIFACT_DIR = ROOT_DIR / "storage" / "models" / "crop_preprocessing"
DEFAULT_FIGURES_DIR = ROOT_DIR / "evaluation" / "dataset_figures"

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def save_crop_charts(
    clean_df: pd.DataFrame,
    missing_before: dict[str, int],
    split_counts: dict[str, int],
    figures_dir: Path,
) -> list[Path]:
    figures_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Class distribution chart
    counts = clean_df[TARGET_COLUMN].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(11, 5))
    counts.plot(kind="bar", color="#1f6042", ax=ax)
    ax.set_title("Crop Recommendation — Class Distribution (After Deduplication)")
    ax.set_xlabel("Crop Class")
    ax.set_ylabel("Number of Samples")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    class_chart = figures_dir / "crop_class_distribution.png"
    fig.savefig(class_chart, dpi=150)
    plt.close(fig)
    saved.append(class_chart)

    # 2. Feature histograms
    fig, axes = plt.subplots(2, 4, figsize=(13, 6))
    for idx, col in enumerate(FEATURE_COLUMNS):
        ax = axes.flat[idx]
        clean_df[col].dropna().hist(bins=25, color="#287a54", edgecolor="white", ax=ax)
        ax.set_title(col)
        ax.set_ylabel("Count")
    axes.flat[-1].axis("off")
    fig.suptitle("Crop Recommendation — Feature Distributions", fontsize=13)
    plt.tight_layout()
    dist_chart = figures_dir / "crop_feature_distributions.png"
    fig.savefig(dist_chart, dpi=150)
    plt.close(fig)
    saved.append(dist_chart)

    # 3. Missing values + split summary chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.bar(list(missing_before.keys()), list(missing_before.values()), color="#b45309")
    ax1.set_title("Missing Values (Raw Dataset)")
    ax1.set_ylabel("Count")
    ax1.tick_params(axis="x", rotation=45)

    ax2.bar(list(split_counts.keys()), list(split_counts.values()), color=["#184a33", "#287a54", "#65a382"])
    ax2.set_title("Train / Val / Test Split Sizes")
    ax2.set_ylabel("Rows")
    plt.tight_layout()
    split_chart = figures_dir / "crop_missing_and_splits.png"
    fig.savefig(split_chart, dpi=150)
    plt.close(fig)
    saved.append(split_chart)

    return saved


def run_pipeline(
    input_csv: Path,
    output_dir: Path,
    artifact_dir: Path,
    figures_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42,
) -> dict[str, object]:
    if not input_csv.exists():
        raise FileNotFoundError(
            f"Crop Recommendation CSV not found at {input_csv}.\n"
            "Download it from https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset "
            f"and save it to {input_csv}"
        )

    logger.info("Loading raw dataset: %s", input_csv)
    raw_df = pd.read_csv(input_csv)

    preprocessor = CropPreprocessor(random_state=random_state)
    clean_df, report = preprocessor.clean_raw_data(raw_df, drop_duplicates=True)
    X_train, X_val, X_test, y_train, y_val, y_test = preprocessor.split_data(
        clean_df,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
    )
    bundle = preprocessor.fit_transform_splits(X_train, X_val, X_test, y_train, y_val, y_test)

    output_dir.mkdir(parents=True, exist_ok=True)
    for split_name, X_part, X_scaled, y_enc in (
        ("train", bundle.X_train, bundle.X_train_scaled, bundle.y_train),
        ("val", bundle.X_val, bundle.X_val_scaled, bundle.y_val),
        ("test", bundle.X_test, bundle.X_test_scaled, bundle.y_test),
    ):
        raw_split = X_part.copy()
        raw_split["label_id"] = y_enc
        raw_split["label"] = [preprocessor.id_to_label[int(i)] for i in y_enc]
        raw_split.to_csv(output_dir / f"{split_name}.csv", index=False)

        np.savez_compressed(
            output_dir / f"{split_name}_scaled.npz",
            X=X_scaled,
            y=y_enc,
        )

    # Save inference artifacts (scaler, label encoder, preprocessing config)
    artifact_paths = preprocessor.save(artifact_dir, cleaning_report=report)

    split_counts = {
        "train": int(len(bundle.y_train)),
        "val": int(len(bundle.y_val)),
        "test": int(len(bundle.y_test)),
    }
    summary = {
        "input_csv": str(input_csv),
        "split_ratios": {"train": train_ratio, "val": val_ratio, "test": test_ratio},
        "random_state": random_state,
        "split_counts": split_counts,
        "num_classes": len(preprocessor.label_to_id),
        "missing_values_before": report.missing_values_before,
        "duplicate_rows_dropped": report.duplicate_rows_dropped,
        "clean_rows": report.clean_rows,
        "artifacts": {k: str(v) for k, v in artifact_paths.items()},
    }
    (output_dir / "split_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Save numerical summary CSV
    clean_df[list(FEATURE_COLUMNS)].describe().T.to_csv(output_dir / "numerical_summary.csv")

    charts = save_crop_charts(clean_df, report.missing_values_before, split_counts, figures_dir)
    logger.info("Processed splits saved to %s", output_dir)
    logger.info("Inference artifacts saved to %s", artifact_dir)
    logger.info("Generated %d EDA charts in %s", len(charts), figures_dir)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Preprocess Crop Recommendation dataset.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--test-ratio", type=float, default=0.15)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args()

    try:
        summary = run_pipeline(
            input_csv=args.input,
            output_dir=args.output_dir,
            artifact_dir=args.artifact_dir,
            figures_dir=args.figures_dir,
            train_ratio=args.train_ratio,
            val_ratio=args.val_ratio,
            test_ratio=args.test_ratio,
            random_state=args.random_state,
        )
    except Exception as exc:
        logger.error("Crop preprocessing failed: %s", exc)
        return 1

    logger.info("Split counts: %s | Classes: %d", summary["split_counts"], summary["num_classes"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
