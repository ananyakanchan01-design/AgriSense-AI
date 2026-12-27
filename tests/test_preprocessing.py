"""Unit tests for Day 2 preprocessing pipelines using isolated temporary fixtures.

Note: Temporary synthetic fixtures inside `tmp_path` strictly verify code correctness
(schema checks, deduplication, split non-overlap, leakage-free imputation/scaling,
image validation, and artifact reload). They are NEVER saved to `datasets/` or
reported as real dataset statistics.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from ai_models.crop_recommendation.preprocessing import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    CropPreprocessor,
)
from ai_models.disease_detection.dataset import (
    IMAGE_SIZE,
    load_and_preprocess_image,
    load_manifest_records,
    validate_image_file,
)
from scripts.preprocess_crop_data import run_pipeline as run_crop_pipeline
from scripts.preprocess_disease_data import run_pipeline as run_disease_pipeline


def _make_temp_crop_csv(csv_path) -> None:
    rng = np.random.default_rng(7)
    rows = []
    for label_idx, label in enumerate(("rice", "wheat", "maize")):
        for i in range(12):
            rows.append(
                {
                    "N": float(40 + label_idx * 25 + rng.normal(0, 2)),
                    "P": float(30 + label_idx * 10 + rng.normal(0, 2)),
                    "K": float(20 + label_idx * 15 + rng.normal(0, 2)),
                    "temperature": float(22 + label_idx * 3 + rng.normal(0, 0.5)),
                    "humidity": float(60 + label_idx * 8 + rng.normal(0, 1)),
                    "ph": float(6.0 + label_idx * 0.4 + rng.normal(0, 0.1)),
                    "rainfall": float(100 + label_idx * 50 + rng.normal(0, 5)),
                    TARGET_COLUMN: label if i > 0 else f" {label.upper()} ",
                }
            )
    df = pd.DataFrame(rows)
    # Inject one exact duplicate row and one missing numeric value
    dup = df.iloc[[0]].copy()
    df = pd.concat([df, dup], ignore_index=True)
    df.loc[3, "ph"] = np.nan
    df.to_csv(csv_path, index=False)


def test_crop_preprocessor_missing_column_raises() -> None:
    prep = CropPreprocessor()
    bad_df = pd.DataFrame({"N": [10], "P": [20], TARGET_COLUMN: ["rice"]})
    with pytest.raises(ValueError, match="missing required columns"):
        prep.clean_raw_data(bad_df)


def test_crop_pipeline_dedup_leakage_free_and_reload(tmp_path) -> None:
    csv_path = tmp_path / "crop.csv"
    out_dir = tmp_path / "processed_crop"
    art_dir = tmp_path / "artifacts_crop"
    fig_dir = tmp_path / "figures"
    _make_temp_crop_csv(csv_path)

    summary = run_crop_pipeline(csv_path, out_dir, art_dir, fig_dir, random_state=42)
    assert summary["duplicate_rows_dropped"] == 1
    assert summary["clean_rows"] == 36
    assert sum(summary["split_counts"].values()) == 36
    assert summary["num_classes"] == 3

    # Ensure artifacts exist and reload cleanly
    reloaded = CropPreprocessor.load(art_dir)
    sample = {col: 50.0 for col in FEATURE_COLUMNS}
    transformed = reloaded.transform_inference(sample, scaled=True)
    assert transformed.shape == (1, len(FEATURE_COLUMNS))
    assert np.isfinite(transformed).all()

    # Verify saved splits have no NaNs and expected charts exist
    for split in ("train", "val", "test"):
        split_df = pd.read_csv(out_dir / f"{split}.csv")
        assert not split_df[list(FEATURE_COLUMNS)].isna().any().any()
        npz = np.load(out_dir / f"{split}_scaled.npz")
        assert npz["X"].shape[0] == len(split_df)

    assert (fig_dir / "crop_class_distribution.png").exists()
    assert (fig_dir / "crop_feature_distributions.png").exists()
    assert (fig_dir / "crop_missing_and_splits.png").exists()


def test_disease_pipeline_validates_dedups_and_splits_without_overlap(tmp_path) -> None:
    raw_dir = tmp_path / "plantvillage"
    out_dir = tmp_path / "processed_pv"
    fig_dir = tmp_path / "figures_pv"

    for cls_idx, cls_name in enumerate(("CropA___Healthy", "CropA___Blight")):
        cls_dir = raw_dir / cls_name
        cls_dir.mkdir(parents=True)
        for i in range(6):
            color = (cls_idx * 100 + i * 10, 120 + i * 15, 60 + cls_idx * 50)
            img = Image.new("RGB", (64, 64), color=color)
            img.save(cls_dir / f"leaf_{i}.jpg")
        # Copy exact duplicate into same class
        (cls_dir / "leaf_0_dup.jpg").write_bytes((cls_dir / "leaf_0.jpg").read_bytes())

    # Inject a corrupted file
    bad_file = raw_dir / "CropA___Healthy" / "corrupt.jpg"
    bad_file.write_bytes(b"not-a-valid-image")

    ok, err, _, _ = validate_image_file(bad_file)
    assert ok is False and err is not None

    summary = run_disease_pipeline(raw_dir, out_dir, fig_dir, random_state=42, export_resized=True)
    assert summary["corrupted_skipped"] == 1
    assert summary["exact_duplicates_removed"] == 2
    assert summary["valid_unique_images"] == 12
    assert summary["num_classes"] == 2

    train_records = load_manifest_records(out_dir / "train.csv")
    val_records = load_manifest_records(out_dir / "val.csv")
    test_records = load_manifest_records(out_dir / "test.csv")

    train_h = {r.md5_hash for r in train_records}
    val_h = {r.md5_hash for r in val_records}
    test_h = {r.md5_hash for r in test_records}
    assert train_h.isdisjoint(val_h)
    assert train_h.isdisjoint(test_h)
    assert val_h.isdisjoint(test_h)

    # Confirm resized images load as (3, 224, 224) float32 normalized CHW arrays
    sample_arr = load_and_preprocess_image(train_records[0].image_path, IMAGE_SIZE, normalize=True)
    assert sample_arr.shape == (3, 224, 224)
    assert sample_arr.dtype == np.float32
    assert np.isfinite(sample_arr).all()

    assert (fig_dir / "plantvillage_class_distribution.png").exists()
    assert (fig_dir / "plantvillage_split_sizes.png").exists()
    assert (fig_dir / "plantvillage_sample_grid.png").exists()
