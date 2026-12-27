"""Compare trained Crop Recommendation models from real JSON evaluation outputs.

Reads `evaluation/crop_metrics/crop_training_summary.json` (never fabricates values)
and generates:
- `evaluation/metrics/crop_model_comparison.md`
- `evaluation/metrics/crop_model_comparison.csv`
- `evaluation/model_comparison/crop_model_comparison.png`

Usage:
    .venv/bin/python evaluation/compare_crop_models.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
SUMMARY_PATH = ROOT_DIR / "evaluation" / "crop_metrics" / "crop_training_summary.json"
OUT_MD = ROOT_DIR / "evaluation" / "metrics" / "crop_model_comparison.md"
OUT_CSV = ROOT_DIR / "evaluation" / "metrics" / "crop_model_comparison.csv"
OUT_PNG = ROOT_DIR / "evaluation" / "model_comparison" / "crop_model_comparison.png"


def main() -> int:
    if not SUMMARY_PATH.exists():
        print(
            f"ERROR: Missing {SUMMARY_PATH}. Run `ai_models/crop_recommendation/train.py` first.",
            file=sys.stderr,
        )
        return 1

    payload = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    candidates = payload["candidates"]
    selected = payload["selected_model_name"]
    test_summary = payload["selected_held_out_test"]
    splits = payload["dataset_splits"]

    rows = []
    for name, entry in candidates.items():
        val = entry["validation_metrics"]
        cv = entry["cv_5fold_train"]
        rows.append(
            {
                "model": name,
                "selected": name == selected,
                "best_params": json.dumps(entry["best_params"]),
                "cv_macro_f1_mean": cv["f1_macro_mean"],
                "cv_macro_f1_std": cv["f1_macro_std"],
                "val_accuracy": val["accuracy"],
                "val_precision_macro": val["precision_macro"],
                "val_recall_macro": val["recall_macro"],
                "val_f1_macro": val["f1_macro"],
                "val_f1_weighted": val["f1_weighted"],
                "inference_ms_per_sample": entry["inference_ms_per_sample"],
                "model_size_kb": entry["model_size_kb"],
            }
        )

    df = pd.DataFrame(rows).sort_values(by="val_f1_macro", ascending=False)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)

    # Plot validation macro F1 vs accuracy and latency
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    x = range(len(df))
    width = 0.35
    ax1.bar([i - width / 2 for i in x], df["val_accuracy"], width=width, label="Val Accuracy", color="#184a33")
    ax1.bar([i + width / 2 for i in x], df["val_f1_macro"], width=width, label="Val Macro F1", color="#287a54")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(df["model"], rotation=15, ha="right")
    ax1.set_ylim(0.0, 1.05)
    ax1.set_title("Validation Performance Comparison")
    ax1.set_ylabel("Score")
    ax1.legend()

    ax2.bar(list(x), df["inference_ms_per_sample"], color="#b45309")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(df["model"], rotation=15, ha="right")
    ax2.set_title("Inference Latency (ms / sample, lower is faster)")
    ax2.set_ylabel("ms / sample")

    plt.tight_layout()
    fig.savefig(OUT_PNG, dpi=150)
    plt.close(fig)

    lines = [
        "# Crop Recommendation — Model Comparison Report",
        "",
        f"> Generated UTC: `{payload['generated_at_utc']}`  ",
        f"> Splits used: `{splits['train_rows']} train / {splits['val_rows']} val / {splits['test_rows']} test`  ",
        f"> Selection rule: `{payload['selection_criterion']}`",
        "",
        "## Validation & 5-Fold Train CV Comparison",
        "",
        "| Model | Selected | 5-Fold Train CV Macro F1 | Val Accuracy | Val Precision | Val Recall | Val Macro F1 | Val Weighted F1 | Latency (ms/sample) | Size (KB) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in df.itertuples(index=False):
        star = "YES" if r.selected else "no"
        lines.append(
            f"| `{r.model}` | {star} | {r.cv_macro_f1_mean:.4f} ± {r.cv_macro_f1_std:.4f} | "
            f"{r.val_accuracy:.4f} | {r.val_precision_macro:.4f} | {r.val_recall_macro:.4f} | "
            f"{r.val_f1_macro:.4f} | {r.val_f1_weighted:.4f} | {r.inference_ms_per_sample:.5f} | {r.model_size_kb:.2f} |"
        )

    lines.extend(
        [
            "",
            f"## Held-Out Test Set Result (Selected Model: `{selected}`)",
            "",
            "| Accuracy | Precision (Macro) | Recall (Macro) | Macro F1 | Weighted F1 | Latency (ms/sample) |",
            "| --- | --- | --- | --- | --- | --- |",
            f"| {test_summary['accuracy']:.4f} | {test_summary['precision_macro']:.4f} | "
            f"{test_summary['recall_macro']:.4f} | {test_summary['f1_macro']:.4f} | "
            f"{test_summary['f1_weighted']:.4f} | {test_summary['inference_ms_per_sample']:.5f} |",
            "",
            "## Limitations",
            "",
            "- Dataset contains 2,200 clean, balanced records (100/crop). Do not interpret high benchmark accuracy as proof of real-world agronomic yield suitability.",
            "",
        ]
    )
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved comparison report to {OUT_MD}")
    print(f"Saved comparison CSV to {OUT_CSV}")
    print(f"Saved comparison chart to {OUT_PNG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
