"""Train, tune, cross-validate, compare, and select Crop Recommendation models.

Uses the exact Day 2 splits under `datasets/processed/crop_recommendation/` and
strictly prevents data leakage:
- Scaling is fit inside sklearn Pipeline for Logistic Regression ONLY.
- Tree models (Random Forest, XGBoost) train on unscaled imputed features.
- 5-fold Stratified CV runs strictly on the training split.
- Hyperparameters are selected using VALIDATION macro F1-score.
- The best model is selected using VALIDATION macro F1-score (never test!).
- The held-out test set is evaluated ONCE on the selected winner (and optionally
  reported separately only after selection is locked in).

Usage:
    .venv/bin/python ai_models/crop_recommendation/train.py
"""

from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.crop_recommendation.evaluate import (
    compute_classification_metrics,
    measure_inference_time_ms,
    save_confusion_matrix_plot,
    save_metrics_json,
)
from ai_models.crop_recommendation.preprocessing import FEATURE_COLUMNS, CropPreprocessor

PROCESSED_DIR = ROOT_DIR / "datasets" / "processed" / "crop_recommendation"
PREP_ARTIFACT_DIR = ROOT_DIR / "storage" / "models" / "crop_preprocessing"
MODEL_SAVE_DIR = ROOT_DIR / "storage" / "models" / "crop_recommendation"
EVAL_DIR = ROOT_DIR / "evaluation" / "crop_metrics"
CM_DIR = ROOT_DIR / "evaluation" / "confusion_matrices"
METRICS_DIR = ROOT_DIR / "evaluation" / "metrics"

RANDOM_STATE = 42

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def load_processed_splits(processed_dir: Path) -> tuple[pd.DataFrame, ...]:
    paths = [processed_dir / f"{name}.csv" for name in ("train", "val", "test")]
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(
                f"Missing processed split: {path}. Run `scripts/preprocess_crop_data.py` first."
            )
    return tuple(pd.read_csv(p) for p in paths)


def try_import_xgboost():
    try:
        from xgboost import XGBClassifier

        return XGBClassifier, None
    except Exception as exc:
        return None, str(exc)


def build_candidate_configs(num_classes: int) -> dict[str, list[dict[str, Any]]]:
    candidates: dict[str, list[dict[str, Any]]] = {
        "logistic_regression": [
            {"C": 0.1, "max_iter": 1000},
            {"C": 1.0, "max_iter": 1000},
            {"C": 10.0, "max_iter": 1000},
        ],
        "random_forest": [
            {"n_estimators": 100, "max_depth": 10, "min_samples_leaf": 1},
            {"n_estimators": 200, "max_depth": None, "min_samples_leaf": 1},
            {"n_estimators": 200, "max_depth": 15, "min_samples_leaf": 2},
        ],
    }
    XGBClassifier, xgb_err = try_import_xgboost()
    if XGBClassifier is not None:
        candidates["xgboost"] = [
            {"n_estimators": 100, "max_depth": 4, "learning_rate": 0.1, "subsample": 0.9},
            {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.1, "subsample": 0.9},
            {"n_estimators": 150, "max_depth": 6, "learning_rate": 0.05, "subsample": 0.8},
        ]
    else:
        logger.warning("XGBoost unavailable (%s). Proceeding with Logistic Regression & Random Forest.", xgb_err)
    return candidates


def instantiate_model(model_name: str, params: dict[str, Any], num_classes: int) -> Any:
    if model_name == "logistic_regression":
        # Scaling inside Pipeline prevents CV fold leakage
        return Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(random_state=RANDOM_STATE, **params)),
            ]
        )
    if model_name == "random_forest":
        return RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=-1, **params)
    if model_name == "xgboost":
        XGBClassifier, err = try_import_xgboost()
        if XGBClassifier is None:
            raise RuntimeError(f"XGBoost requested but unavailable: {err}")
        return XGBClassifier(
            objective="multi:softprob",
            num_class=num_classes,
            eval_metric="mlogloss",
            random_state=RANDOM_STATE,
            n_jobs=2,
            **params,
        )
    raise ValueError(f"Unknown model name: {model_name}")


def train_and_select() -> dict[str, Any]:
    np.random.seed(RANDOM_STATE)
    train_df, val_df, test_df = load_processed_splits(PROCESSED_DIR)
    preprocessor = CropPreprocessor.load(PREP_ARTIFACT_DIR)

    feature_cols = list(FEATURE_COLUMNS)
    class_names = [preprocessor.id_to_label[i] for i in range(len(preprocessor.id_to_label))]
    num_classes = len(class_names)

    X_train = train_df[feature_cols].to_numpy(dtype=np.float64)
    y_train = train_df["label_id"].to_numpy(dtype=np.int64)
    X_val = val_df[feature_cols].to_numpy(dtype=np.float64)
    y_val = val_df["label_id"].to_numpy(dtype=np.int64)
    X_test = test_df[feature_cols].to_numpy(dtype=np.float64)
    y_test = test_df["label_id"].to_numpy(dtype=np.int64)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    candidates = build_candidate_configs(num_classes)

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    CM_DIR.mkdir(parents=True, exist_ok=True)
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_SAVE_DIR.mkdir(parents=True, exist_ok=True)

    model_results: dict[str, dict[str, Any]] = {}
    best_estimators: dict[str, Any] = {}

    for model_name, param_grid in candidates.items():
        logger.info("=== Tuning %s (%d configs, 5-fold CV on train) ===", model_name, len(param_grid))
        best_val_f1 = -1.0
        best_entry: dict[str, Any] | None = None
        best_estimator: Any | None = None
        tuning_history: list[dict[str, Any]] = []

        for params in param_grid:
            est = instantiate_model(model_name, params, num_classes)
            t0 = time.perf_counter()
            est.fit(X_train, y_train)
            fit_seconds = round(time.perf_counter() - t0, 4)

            val_preds = est.predict(X_val)
            val_metrics = compute_classification_metrics(y_val, val_preds, class_names)
            tuning_history.append(
                {
                    "params": params,
                    "fit_time_sec": fit_seconds,
                    "val_accuracy": val_metrics["accuracy"],
                    "val_f1_macro": val_metrics["f1_macro"],
                    "val_f1_weighted": val_metrics["f1_weighted"],
                }
            )
            logger.info(
                "  params=%s | val_acc=%.4f | val_macro_f1=%.4f | fit=%.3fs",
                params,
                val_metrics["accuracy"],
                val_metrics["f1_macro"],
                fit_seconds,
            )

            if val_metrics["f1_macro"] > best_val_f1:
                best_val_f1 = val_metrics["f1_macro"]
                best_estimator = est
                best_entry = {
                    "model_name": model_name,
                    "best_params": params,
                    "fit_time_sec": fit_seconds,
                    "validation_metrics": val_metrics,
                    "tuning_history": tuning_history,
                }

        assert best_estimator is not None and best_entry is not None

        # 5-fold stratified CV on training set for the selected hyperparameter config
        cv_est = instantiate_model(model_name, best_entry["best_params"], num_classes)
        cv_scores = cross_validate(
            cv_est,
            X_train,
            y_train,
            cv=cv,
            scoring=["accuracy", "f1_macro", "f1_weighted"],
            n_jobs=1,
        )
        best_entry["cv_5fold_train"] = {
            "accuracy_mean": round(float(cv_scores["test_accuracy"].mean()), 6),
            "accuracy_std": round(float(cv_scores["test_accuracy"].std()), 6),
            "f1_macro_mean": round(float(cv_scores["test_f1_macro"].mean()), 6),
            "f1_macro_std": round(float(cv_scores["test_f1_macro"].std()), 6),
            "f1_weighted_mean": round(float(cv_scores["test_f1_weighted"].mean()), 6),
            "f1_weighted_std": round(float(cv_scores["test_f1_weighted"].std()), 6),
        }

        # Measure inference latency & serialized model size
        model_path = MODEL_SAVE_DIR / f"{model_name}.joblib"
        joblib.dump(best_estimator, model_path)
        model_size_kb = round(model_path.stat().st_size / 1024.0, 2)
        latency_ms = measure_inference_time_ms(best_estimator, X_val)

        best_entry["model_size_kb"] = model_size_kb
        best_entry["inference_ms_per_sample"] = latency_ms
        best_entry["uses_internal_scaler"] = model_name == "logistic_regression"
        best_entry["artifact_path"] = str(model_path.relative_to(ROOT_DIR))

        # Save validation confusion matrix plot for each candidate
        save_confusion_matrix_plot(
            best_entry["validation_metrics"]["confusion_matrix"],
            class_names,
            f"{model_name} — Validation Confusion Matrix",
            CM_DIR / f"crop_{model_name}_val_cm.png",
        )
        save_metrics_json(best_entry, EVAL_DIR / f"{model_name}_val_metrics.json")

        model_results[model_name] = best_entry
        best_estimators[model_name] = best_estimator

    # SELECT BEST MODEL STRICTLY BY VALIDATION MACRO F1 (tie-break: lower latency, smaller size)
    selected_name = max(
        model_results.keys(),
        key=lambda k: (
            model_results[k]["validation_metrics"]["f1_macro"],
            -model_results[k]["inference_ms_per_sample"],
            -model_results[k]["model_size_kb"],
        ),
    )
    selected_model = best_estimators[selected_name]
    logger.info(
        "=== SELECTED BEST MODEL (by validation macro F1): %s (val_f1_macro=%.4f) ===",
        selected_name,
        model_results[selected_name]["validation_metrics"]["f1_macro"],
    )

    # EVALUATE THE SELECTED MODEL ONCE ON THE HELD-OUT TEST SET
    test_preds = selected_model.predict(X_test)
    test_metrics = compute_classification_metrics(y_test, test_preds, class_names)
    test_latency_ms = measure_inference_time_ms(selected_model, X_test)

    save_confusion_matrix_plot(
        test_metrics["confusion_matrix"],
        class_names,
        f"Selected Model ({selected_name}) — Held-Out Test Confusion Matrix",
        CM_DIR / f"crop_{selected_name}_test_cm.png",
    )

    # Save winner artifacts cleanly
    winner_path = MODEL_SAVE_DIR / "best_model.joblib"
    joblib.dump(selected_model, winner_path)

    metadata = {
        "model_version": "crop_rec_v1",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "selected_model_name": selected_name,
        "selection_criterion": "validation_macro_f1 (tie-break: lower latency, smaller size)",
        "best_params": model_results[selected_name]["best_params"],
        "uses_internal_scaler": selected_name == "logistic_regression",
        "feature_columns": feature_cols,
        "num_classes": num_classes,
        "class_names": class_names,
        "dataset_splits": {
            "train_rows": int(len(train_df)),
            "val_rows": int(len(val_df)),
            "test_rows": int(len(test_df)),
        },
        "random_state": RANDOM_STATE,
        "preprocessing_artifact_dir": str(PREP_ARTIFACT_DIR.relative_to(ROOT_DIR)),
        "model_artifact_path": str(winner_path.relative_to(ROOT_DIR)),
        "model_size_kb": round(winner_path.stat().st_size / 1024.0, 2),
        "test_inference_ms_per_sample": test_latency_ms,
        "held_out_test_metrics": test_metrics,
        "limitations": [
            "Trained on the 2,200-row Kaggle Crop Recommendation benchmark (100 rows/class).",
            "Synthetic/clean distribution inflates accuracy; treat output as experimental decision support, not agronomic validation.",
        ],
    }

    # Save metadata both beside the model and in evaluation directories
    (MODEL_SAVE_DIR / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    save_metrics_json(metadata, EVAL_DIR / "selected_model_test_metrics.json")

    summary_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "selected_model_name": selected_name,
        "selection_criterion": metadata["selection_criterion"],
        "dataset_splits": metadata["dataset_splits"],
        "candidates": model_results,
        "selected_held_out_test": {
            "accuracy": test_metrics["accuracy"],
            "precision_macro": test_metrics["precision_macro"],
            "recall_macro": test_metrics["recall_macro"],
            "f1_macro": test_metrics["f1_macro"],
            "f1_weighted": test_metrics["f1_weighted"],
            "inference_ms_per_sample": test_latency_ms,
        },
    }
    save_metrics_json(summary_payload, EVAL_DIR / "crop_training_summary.json")
    save_metrics_json(summary_payload, METRICS_DIR / "crop_training_summary.json")

    logger.info(
        "Held-out TEST (%s): acc=%.4f | macro_f1=%.4f | weighted_f1=%.4f | latency=%.4f ms/sample",
        selected_name,
        test_metrics["accuracy"],
        test_metrics["f1_macro"],
        test_metrics["f1_weighted"],
        test_latency_ms,
    )
    return summary_payload


def main() -> int:
    try:
        train_and_select()
    except Exception as exc:
        logger.error("Crop model training failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
