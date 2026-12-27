"""Held-out test evaluation for trained PlantVillage disease detection checkpoints.

Evaluates a saved checkpoint ONCE on `test.csv`, producing real metrics:
- Accuracy, Precision (macro), Recall (macro), Macro F1, Weighted F1
- Per-class classification report
- Confusion matrix JSON + PNG
- Model size (MB) and average inference latency (ms/image)

Usage (Colab / PyTorch environment):
    python ai_models/disease_detection/evaluate.py --arch mobilenet_v3_small
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.disease_detection.dataset import load_label_mapping, load_manifest_records
from ai_models.disease_detection.train import (
    DEFAULT_EVAL_DIR,
    DEFAULT_MANIFEST_DIR,
    DEFAULT_OUTPUT_DIR,
    build_model,
    get_transforms,
    select_device,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def evaluate_checkpoint(
    arch: str,
    manifest_dir: Path,
    model_dir: Path,
    eval_dir: Path,
    batch_size: int = 32,
    device_str: str = "auto",
) -> dict:
    run_dir = model_dir / arch
    ckpt_path = run_dir / "best_model.pt"
    mapping_path = run_dir / "label_mapping.json"
    test_csv = manifest_dir / "test.csv"

    for p in (ckpt_path, mapping_path, test_csv):
        if not p.exists():
            raise FileNotFoundError(f"Required file missing for evaluation: {p}")

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import torch
        from PIL import Image
        from sklearn.metrics import (
            accuracy_score,
            classification_report,
            confusion_matrix,
            f1_score,
            precision_score,
            recall_score,
        )
        from torch.utils.data import DataLoader, Dataset
    except ImportError as exc:
        raise ImportError(
            "PyTorch / torchvision are required to evaluate CNN checkpoints. "
            "Run in Google Colab or install `ai_models/requirements-ml.txt`."
        ) from exc

    device = select_device(device_str)
    label_to_id, id_to_label = load_label_mapping(mapping_path)
    class_names = [id_to_label[i] for i in range(len(id_to_label))]

    ckpt = torch.load(ckpt_path, map_location=device)
    model = build_model(arch=ckpt["arch"], num_classes=ckpt["num_classes"], pretrained=False).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    _, eval_tf = get_transforms()
    test_samples = load_manifest_records(test_csv, repo_root=ROOT_DIR)

    class _TestDataset(Dataset):
        def __len__(self):
            return len(test_samples)

        def __getitem__(self, idx):
            s = test_samples[idx]
            with Image.open(s.image_path) as img:
                return eval_tf(img.convert("RGB")), s.label_id

    loader = DataLoader(_TestDataset(), batch_size=batch_size, shuffle=False)

    y_true, y_pred = [], []
    start = time.perf_counter()
    with torch.no_grad():
        for x_batch, y_batch in loader:
            logits = model(x_batch.to(device))
            y_pred.extend(logits.argmax(dim=1).cpu().tolist())
            y_true.extend(y_batch.tolist())
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    latency_per_img_ms = round(elapsed_ms / max(len(test_samples), 1), 4)

    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)
    cm = confusion_matrix(y_true_arr, y_pred_arr, labels=list(range(len(class_names))))
    report = classification_report(
        y_true_arr,
        y_pred_arr,
        labels=list(range(len(class_names))),
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    cfg_path = run_dir / "training_config.json"
    is_prelim = False
    if cfg_path.exists():
        is_prelim = bool(json.loads(cfg_path.read_text(encoding="utf-8")).get("preliminary_subset", False))

    metrics = {
        "arch": arch,
        "device_used": str(device),
        "test_samples": len(test_samples),
        "preliminary_subset": is_prelim,
        "accuracy": round(float(accuracy_score(y_true_arr, y_pred_arr)), 6),
        "precision_macro": round(float(precision_score(y_true_arr, y_pred_arr, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true_arr, y_pred_arr, average="macro", zero_division=0)), 6),
        "f1_macro": round(float(f1_score(y_true_arr, y_pred_arr, average="macro", zero_division=0)), 6),
        "f1_weighted": round(float(f1_score(y_true_arr, y_pred_arr, average="weighted", zero_division=0)), 6),
        "model_size_mb": round(ckpt_path.stat().st_size / (1024 * 1024), 2),
        "inference_ms_per_image": latency_per_img_ms,
        "gradcam_target_layer": ckpt.get("gradcam_target_layer"),
        "per_class_report": report,
        "confusion_matrix": cm.tolist(),
        "note": (
            "PlantVillage images are controlled lab photos; these metrics do NOT guarantee "
            "real-world field performance. Evaluate separately on PlantDoc with explicit class mapping."
        ),
    }

    eval_dir.mkdir(parents=True, exist_ok=True)
    out_json = eval_dir / f"{arch}_test_metrics.json"
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # Confusion matrix plot
    cm_dir = ROOT_DIR / "evaluation" / "confusion_matrices"
    cm_dir.mkdir(parents=True, exist_ok=True)
    fig_sz = max(8, len(class_names) * 0.35)
    fig, ax = plt.subplots(figsize=(fig_sz, fig_sz * 0.9))
    ax.imshow(cm, cmap="Greens", interpolation="nearest")
    ax.set_title(f"{arch} — Held-Out Test Confusion Matrix")
    ax.set_xlabel("Predicted Class ID")
    ax.set_ylabel("True Class ID")
    plt.tight_layout()
    fig.savefig(cm_dir / f"disease_{arch}_test_cm.png", dpi=150)
    plt.close(fig)

    logger.info("Saved test evaluation to %s (macro_f1=%.4f)", out_json, metrics["f1_macro"])
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate trained PlantVillage checkpoint on held-out test set.")
    parser.add_argument("--arch", required=True)
    parser.add_argument("--manifest-dir", type=Path, default=DEFAULT_MANIFEST_DIR)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--eval-dir", type=Path, default=DEFAULT_EVAL_DIR)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()

    try:
        evaluate_checkpoint(
            arch=args.arch,
            manifest_dir=args.manifest_dir,
            model_dir=args.model_dir,
            eval_dir=args.eval_dir,
            batch_size=args.batch_size,
            device_str=args.device,
        )
    except Exception as exc:
        logger.error("Disease evaluation failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
