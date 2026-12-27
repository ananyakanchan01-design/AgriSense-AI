"""Evaluation utilities for Crop Recommendation classification models."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: list[str],
) -> dict[str, Any]:
    """Compute real multi-class classification metrics from model predictions."""
    labels = list(range(len(class_names)))
    report_dict = classification_report(
        y_true,
        y_pred,
        labels=labels,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 6),
        "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 6),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 6),
        "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 6),
        "per_class_report": report_dict,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }


def measure_inference_time_ms(model: Any, X: np.ndarray, repeats: int = 50) -> float:
    """Measure average inference time in milliseconds per batch and per sample."""
    # Warm-up call
    _ = model.predict(X)
    start = time.perf_counter()
    for _ in range(repeats):
        _ = model.predict(X)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    per_sample_ms = elapsed_ms / (repeats * max(len(X), 1))
    return round(float(per_sample_ms), 6)


def save_confusion_matrix_plot(
    cm: np.ndarray | list[list[int]],
    class_names: list[str],
    title: str,
    output_path: Path,
) -> Path:
    cm_arr = np.asarray(cm)
    fig_size = max(8, len(class_names) * 0.45)
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.9))
    im = ax.imshow(cm_arr, interpolation="nearest", cmap="Greens")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    ticks = np.arange(len(class_names))
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels(class_names, rotation=60, ha="right", fontsize=8)
    ax.set_yticklabels(class_names, fontsize=8)
    ax.set_ylabel("True Crop")
    ax.set_xlabel("Predicted Crop")
    ax.set_title(title, fontsize=11)

    thresh = cm_arr.max() / 2.0 if cm_arr.size else 0
    for i in range(cm_arr.shape[0]):
        for j in range(cm_arr.shape[1]):
            val = int(cm_arr[i, j])
            if val > 0:
                ax.text(
                    j,
                    i,
                    str(val),
                    ha="center",
                    va="center",
                    color="white" if val > thresh else "black",
                    fontsize=7,
                )

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def save_metrics_json(metrics: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return output_path
