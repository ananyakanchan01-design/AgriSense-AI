"""Reusable preprocessing pipeline for the Crop Recommendation dataset.

Guarantees leakage-free handling:
- Schema & target validation
- Exact duplicate removal BEFORE train/validation/test splitting
- Missing-value imputation using training-split medians ONLY
- Optional StandardScaler fit strictly on the training split
- Persistent JSON config + joblib scaler + label mapping for future inference
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

FEATURE_COLUMNS: tuple[str, ...] = (
    "N",
    "P",
    "K",
    "temperature",
    "humidity",
    "ph",
    "rainfall",
)
TARGET_COLUMN = "label"


@dataclass
class CleaningReport:
    raw_rows: int
    raw_columns: list[str]
    missing_values_before: dict[str, int]
    missing_target_rows_dropped: int
    duplicate_rows_found: int
    duplicate_rows_dropped: int
    non_numeric_coerced_to_nan: dict[str, int]
    clean_rows: int
    num_classes: int
    class_counts: dict[str, int]


@dataclass
class SplitBundle:
    X_train: pd.DataFrame
    X_val: pd.DataFrame
    X_test: pd.DataFrame
    y_train: np.ndarray
    y_val: np.ndarray
    y_test: np.ndarray
    X_train_scaled: np.ndarray
    X_val_scaled: np.ndarray
    X_test_scaled: np.ndarray


class CropPreprocessor:
    """Fit-once, transform-many preprocessor for Crop Recommendation tabular data."""

    def __init__(
        self,
        feature_columns: tuple[str, ...] = FEATURE_COLUMNS,
        target_column: str = TARGET_COLUMN,
        random_state: int = 42,
    ) -> None:
        self.feature_columns = list(feature_columns)
        self.target_column = target_column
        self.random_state = random_state

        self.train_medians: dict[str, float] = {}
        self.label_to_id: dict[str, int] = {}
        self.id_to_label: dict[int, str] = {}
        self.scaler: StandardScaler = StandardScaler()
        self.is_fitted: bool = False

    def validate_schema(self, df: pd.DataFrame, require_target: bool = True) -> None:
        required = list(self.feature_columns)
        if require_target:
            required.append(self.target_column)
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(
                f"Dataset is missing required columns: {missing}. "
                f"Found columns: {list(df.columns)}"
            )

    def clean_raw_data(
        self,
        df: pd.DataFrame,
        drop_duplicates: bool = True,
    ) -> tuple[pd.DataFrame, CleaningReport]:
        """Validate schema, coerce features to numeric, report missing values, and deduplicate.

        Note: Feature NaN values are NOT imputed here — imputation happens using the
        training-split median inside `fit_transform` to avoid data leakage.
        """
        self.validate_schema(df, require_target=True)

        work = df[self.feature_columns + [self.target_column]].copy()
        raw_rows = len(work)
        missing_before = {col: int(work[col].isna().sum()) for col in work.columns}

        # Normalize target strings cleanly
        work[self.target_column] = work[self.target_column].astype("string").str.strip().str.lower()
        empty_target_mask = work[self.target_column].isna() | (work[self.target_column] == "")
        missing_target_dropped = int(empty_target_mask.sum())
        if missing_target_dropped > 0:
            logger.warning("Dropping %d rows with missing/empty target label.", missing_target_dropped)
            work = work.loc[~empty_target_mask].copy()

        # Coerce feature columns to numeric, tracking any invalid strings
        non_numeric_coerced: dict[str, int] = {}
        for col in self.feature_columns:
            pre_na = int(work[col].isna().sum())
            work[col] = pd.to_numeric(work[col], errors="coerce")
            post_na = int(work[col].isna().sum())
            non_numeric_coerced[col] = post_na - pre_na

        # Detect and remove exact duplicates across features + target before splitting
        duplicate_rows_found = int(work.duplicated(subset=self.feature_columns + [self.target_column]).sum())
        duplicate_rows_dropped = 0
        if drop_duplicates and duplicate_rows_found > 0:
            work = work.drop_duplicates(subset=self.feature_columns + [self.target_column]).reset_index(drop=True)
            duplicate_rows_dropped = duplicate_rows_found
            logger.info("Removed %d exact duplicate rows prior to splitting.", duplicate_rows_dropped)
        else:
            work = work.reset_index(drop=True)

        class_counts = {
            str(k): int(v) for k, v in work[self.target_column].value_counts().sort_index().items()
        }

        report = CleaningReport(
            raw_rows=raw_rows,
            raw_columns=list(df.columns),
            missing_values_before=missing_before,
            missing_target_rows_dropped=missing_target_dropped,
            duplicate_rows_found=duplicate_rows_found,
            duplicate_rows_dropped=duplicate_rows_dropped,
            non_numeric_coerced_to_nan=non_numeric_coerced,
            clean_rows=len(work),
            num_classes=len(class_counts),
            class_counts=class_counts,
        )
        return work, report

    def split_data(
        self,
        clean_df: pd.DataFrame,
        train_ratio: float = 0.70,
        val_ratio: float = 0.15,
        test_ratio: float = 0.15,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.Series]:
        total = train_ratio + val_ratio + test_ratio
        if not np.isclose(total, 1.0):
            raise ValueError(f"Split ratios must sum to 1.0, got {total:.4f}.")
        if len(clean_df) < 10:
            raise ValueError(f"Dataset too small to split reliably ({len(clean_df)} rows).")

        X = clean_df[self.feature_columns].copy()
        y = clean_df[self.target_column].astype(str).copy()

        # Verify every class has enough samples for stratified splitting
        min_count = int(y.value_counts().min())
        if min_count < 3:
            raise ValueError(
                f"Stratified train/val/test split requires >=3 samples per class, "
                f"but smallest class has {min_count}."
            )

        # First split off test set
        X_temp, X_test, y_temp, y_test = train_test_split(
            X,
            y,
            test_size=test_ratio,
            stratify=y,
            random_state=self.random_state,
        )

        # Then split remaining into train and val
        relative_val_ratio = val_ratio / (train_ratio + val_ratio)
        X_train, X_val, y_train, y_val = train_test_split(
            X_temp,
            y_temp,
            test_size=relative_val_ratio,
            stratify=y_temp,
            random_state=self.random_state,
        )

        # Guarantee zero index overlap
        train_idx, val_idx, test_idx = set(X_train.index), set(X_val.index), set(X_test.index)
        assert train_idx.isdisjoint(val_idx), "Train and val splits overlap!"
        assert train_idx.isdisjoint(test_idx), "Train and test splits overlap!"
        assert val_idx.isdisjoint(test_idx), "Val and test splits overlap!"

        return X_train, X_val, X_test, y_train, y_val, y_test

    def fit_transform_splits(
        self,
        X_train: pd.DataFrame,
        X_val: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_val: pd.Series,
        y_test: pd.Series,
    ) -> SplitBundle:
        """Fit medians, label encoder, and scaler strictly on training data."""
        classes = sorted(set(y_train.astype(str).unique()))
        self.label_to_id = {label: idx for idx, label in enumerate(classes)}
        self.id_to_label = {idx: label for label, idx in self.label_to_id.items()}

        unknown_val = set(y_val.astype(str).unique()) - set(self.label_to_id)
        unknown_test = set(y_test.astype(str).unique()) - set(self.label_to_id)
        if unknown_val or unknown_test:
            raise ValueError(
                f"Unseen classes outside training split: val={unknown_val}, test={unknown_test}"
            )

        self.train_medians = {
            col: float(X_train[col].median()) for col in self.feature_columns
        }

        X_train_imp = X_train[self.feature_columns].fillna(self.train_medians).copy()
        X_val_imp = X_val[self.feature_columns].fillna(self.train_medians).copy()
        X_test_imp = X_test[self.feature_columns].fillna(self.train_medians).copy()

        X_train_scaled = self.scaler.fit_transform(X_train_imp.to_numpy(dtype=np.float64))
        X_val_scaled = self.scaler.transform(X_val_imp.to_numpy(dtype=np.float64))
        X_test_scaled = self.scaler.transform(X_test_imp.to_numpy(dtype=np.float64))

        y_train_enc = np.array([self.label_to_id[str(lbl)] for lbl in y_train], dtype=np.int64)
        y_val_enc = np.array([self.label_to_id[str(lbl)] for lbl in y_val], dtype=np.int64)
        y_test_enc = np.array([self.label_to_id[str(lbl)] for lbl in y_test], dtype=np.int64)

        self.is_fitted = True

        return SplitBundle(
            X_train=X_train_imp,
            X_val=X_val_imp,
            X_test=X_test_imp,
            y_train=y_train_enc,
            y_val=y_val_enc,
            y_test=y_test_enc,
            X_train_scaled=X_train_scaled,
            X_val_scaled=X_val_scaled,
            X_test_scaled=X_test_scaled,
        )

    def transform_inference(self, features: pd.DataFrame | dict[str, float], scaled: bool = True) -> np.ndarray:
        """Transform new soil/weather inputs for model inference using fitted train artifacts."""
        if not self.is_fitted:
            raise RuntimeError("CropPreprocessor must be fitted or loaded before inference transform.")
        frame = pd.DataFrame([features]) if isinstance(features, dict) else features.copy()
        self.validate_schema(frame, require_target=False)
        for col in self.feature_columns:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
        imputed = frame[self.feature_columns].fillna(self.train_medians).to_numpy(dtype=np.float64)
        if scaled:
            return self.scaler.transform(imputed)
        return imputed

    def save(self, output_dir: Path, cleaning_report: CleaningReport | None = None) -> dict[str, Path]:
        if not self.is_fitted:
            raise RuntimeError("Cannot save an unfitted CropPreprocessor.")
        output_dir.mkdir(parents=True, exist_ok=True)

        scaler_path = output_dir / "scaler.joblib"
        labels_path = output_dir / "label_mapping.json"
        config_path = output_dir / "preprocessing_config.json"

        joblib.dump(self.scaler, scaler_path)
        labels_path.write_text(
            json.dumps(
                {
                    "label_to_id": self.label_to_id,
                    "id_to_label": {str(k): v for k, v in self.id_to_label.items()},
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        config_payload: dict[str, Any] = {
            "feature_columns": self.feature_columns,
            "target_column": self.target_column,
            "random_state": self.random_state,
            "train_medians": self.train_medians,
            "scaler_mean": self.scaler.mean_.tolist(),
            "scaler_scale": self.scaler.scale_.tolist(),
            "num_classes": len(self.label_to_id),
        }
        if cleaning_report is not None:
            config_payload["cleaning_report"] = asdict(cleaning_report)
        config_path.write_text(json.dumps(config_payload, indent=2), encoding="utf-8")

        return {
            "scaler": scaler_path,
            "label_mapping": labels_path,
            "config": config_path,
        }

    @classmethod
    def load(cls, artifact_dir: Path) -> "CropPreprocessor":
        config_path = artifact_dir / "preprocessing_config.json"
        labels_path = artifact_dir / "label_mapping.json"
        scaler_path = artifact_dir / "scaler.joblib"

        for path in (config_path, labels_path, scaler_path):
            if not path.exists():
                raise FileNotFoundError(f"Missing preprocessing artifact: {path}")

        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        labels = json.loads(labels_path.read_text(encoding="utf-8"))

        instance = cls(
            feature_columns=tuple(cfg["feature_columns"]),
            target_column=cfg["target_column"],
            random_state=int(cfg["random_state"]),
        )
        instance.train_medians = {k: float(v) for k, v in cfg["train_medians"].items()}
        instance.label_to_id = {k: int(v) for k, v in labels["label_to_id"].items()}
        instance.id_to_label = {int(k): v for k, v in labels["id_to_label"].items()}
        instance.scaler = joblib.load(scaler_path)
        instance.is_fitted = True
        return instance
