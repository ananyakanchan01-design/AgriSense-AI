"""Transfer-learning training pipeline for PlantVillage crop disease detection.

Supports:
- `mobilenet_v3_small`
- `mobilenet_v3_large`
- `efficientnet_b0`

Designed to run on **Google Colab (free GPU)** or any machine with PyTorch +
torchvision and the preprocessed Day 2 manifest CSVs (`train.csv`, `val.csv`, `test.csv`).

Features:
- Pretrained ImageNet weights (fallback `--no-pretrained` if offline)
- Replaces classification head dynamically for actual dataset classes
- Consistent 224x224 resize; training augmentation vs deterministic val/test transforms
- Inverse-frequency class weighting (`--use-class-weights`) for imbalanced classes
- Early stopping + best checkpoint selection strictly by VALIDATION macro F1-score
- Test set remains untouched during training/selection (evaluated once by `evaluate.py`)
- `--subset-per-class` option clearly stamps `"preliminary_subset": true` in outputs

Usage (Colab / GPU environment):
    python ai_models/disease_detection/train.py --arch mobilenet_v3_small --epochs 10 --batch-size 32
    python ai_models/disease_detection/train.py --arch efficientnet_b0 --epochs 12 --use-class-weights
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_models.disease_detection.dataset import (
    IMAGE_SIZE,
    IMAGENET_MEAN,
    IMAGENET_STD,
    load_label_mapping,
    load_manifest_records,
)

# Exact target convolutional layer names used for Grad-CAM on Day 4
GRADCAM_TARGET_LAYERS: dict[str, str] = {
    "mobilenet_v3_small": "features.12",
    "mobilenet_v3_large": "features.16",
    "efficientnet_b0": "features.8",
}

DEFAULT_MANIFEST_DIR = ROOT_DIR / "datasets" / "processed" / "plantvillage"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "storage" / "models" / "disease_detection"
DEFAULT_EVAL_DIR = ROOT_DIR / "evaluation" / "disease_metrics"

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    import torch

    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def select_device(requested: str = "auto"):
    import torch

    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def build_model(arch: str, num_classes: int, pretrained: bool = True):
    """Build a torchvision backbone with classification head matched to actual classes."""
    import torch.nn as nn
    from torchvision import models

    if arch == "mobilenet_v3_small":
        weights = models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        model = models.mobilenet_v3_small(weights=weights)
        in_features = model.classifier[-1].in_features
        model.classifier[-1] = nn.Linear(in_features, num_classes)
        return model

    if arch == "mobilenet_v3_large":
        weights = models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
        model = models.mobilenet_v3_large(weights=weights)
        in_features = model.classifier[-1].in_features
        model.classifier[-1] = nn.Linear(in_features, num_classes)
        return model

    if arch == "efficientnet_b0":
        weights = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
        model = models.efficientnet_b0(weights=weights)
        in_features = model.classifier[-1].in_features
        model.classifier[-1] = nn.Linear(in_features, num_classes)
        return model

    raise ValueError(
        f"Unsupported architecture '{arch}'. Choose from: {sorted(GRADCAM_TARGET_LAYERS.keys())}"
    )


def get_gradcam_target_layer(arch: str) -> str:
    if arch not in GRADCAM_TARGET_LAYERS:
        raise ValueError(f"No Grad-CAM target layer registered for '{arch}'.")
    return GRADCAM_TARGET_LAYERS[arch]


def get_transforms(image_size: tuple[int, int] = IMAGE_SIZE):
    from torchvision import transforms

    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(image_size, scale=(0.8, 1.0)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=15),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.04),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize(image_size),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )
    return train_tf, eval_tf


def compute_class_weights(train_labels: list[int], num_classes: int):
    import torch

    counts = np.bincount(np.asarray(train_labels, dtype=np.int64), minlength=num_classes).astype(np.float32)
    counts = np.maximum(counts, 1.0)
    weights = counts.sum() / (num_classes * counts)
    return torch.tensor(weights, dtype=torch.float32)


def maybe_subset_manifest(manifest_csv: Path, subset_per_class: int | None, seed: int) -> Path:
    """Optionally create a deterministic per-class subset manifest for preliminary checks."""
    if subset_per_class is None:
        return manifest_csv
    df = pd.read_csv(manifest_csv)
    sampled = (
        df.groupby("label_id", group_keys=False)
        .apply(lambda g: g.sample(n=min(len(g), subset_per_class), random_state=seed))
        .reset_index(drop=True)
    )
    tmp_path = manifest_csv.parent / f"_prelim_subset_{subset_per_class}_{manifest_csv.name}"
    sampled.to_csv(tmp_path, index=False)
    return tmp_path


def save_training_curves(history: list[dict[str, float]], out_dir: Path, arch: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = [h["epoch"] for h in history]
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    ax1.plot(epochs, [h["train_loss"] for h in history], label="Train Loss", marker="o")
    ax1.plot(epochs, [h["val_loss"] for h in history], label="Val Loss", marker="o")
    ax1.set_title(f"{arch} — Loss Curve")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Cross-Entropy Loss")
    ax1.legend()

    ax2.plot(epochs, [h["train_acc"] for h in history], label="Train Accuracy", marker="o")
    ax2.plot(epochs, [h["val_acc"] for h in history], label="Val Accuracy", marker="o")
    ax2.plot(epochs, [h["val_f1_macro"] for h in history], label="Val Macro F1", marker="s")
    ax2.set_title(f"{arch} — Accuracy & Macro F1 Curve")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Score")
    ax2.set_ylim(0.0, 1.05)
    ax2.legend()

    plt.tight_layout()
    fig.savefig(out_dir / f"{arch}_training_curves.png", dpi=150)
    plt.close(fig)


def train(args: argparse.Namespace) -> dict[str, Any]:
    # Validate dataset presence BEFORE attempting heavy torch imports
    train_csv = args.manifest_dir / "train.csv"
    val_csv = args.manifest_dir / "val.csv"
    mapping_path = args.manifest_dir / "label_mapping.json"
    for p in (train_csv, val_csv, mapping_path):
        if not p.exists():
            raise FileNotFoundError(
                f"Missing preprocessed PlantVillage file: {p}. "
                "Download PlantVillage and run `scripts/preprocess_disease_data.py` first."
            )

    try:
        import torch
        import torch.nn as nn
        from PIL import Image
        from sklearn.metrics import accuracy_score, f1_score
        from torch.utils.data import DataLoader, Dataset
    except ImportError as exc:
        raise ImportError(
            "PyTorch / torchvision are required for CNN training. "
            "Run this script in Google Colab (free GPU) or install `ai_models/requirements-ml.txt`."
        ) from exc

    set_seed(args.seed)
    device = select_device(args.device)
    label_to_id, id_to_label = load_label_mapping(mapping_path)
    num_classes = len(label_to_id)

    used_train_csv = maybe_subset_manifest(train_csv, args.subset_per_class, args.seed)
    used_val_csv = maybe_subset_manifest(val_csv, args.subset_per_class, args.seed)
    train_samples = load_manifest_records(used_train_csv, repo_root=ROOT_DIR)
    val_samples = load_manifest_records(used_val_csv, repo_root=ROOT_DIR)
    is_preliminary = args.subset_per_class is not None

    train_tf, eval_tf = get_transforms(IMAGE_SIZE)

    class _ManifestDataset(Dataset):
        def __init__(self, samples, tf):
            self.samples = samples
            self.tf = tf

        def __len__(self):
            return len(self.samples)

        def __getitem__(self, idx):
            s = self.samples[idx]
            with Image.open(s.image_path) as img:
                return self.tf(img.convert("RGB")), s.label_id

    train_loader = DataLoader(
        _ManifestDataset(train_samples, train_tf),
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.num_workers,
        pin_memory=(device.type == "cuda"),
    )
    val_loader = DataLoader(
        _ManifestDataset(val_samples, eval_tf),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
        pin_memory=(device.type == "cuda"),
    )

    model = build_model(args.arch, num_classes=num_classes, pretrained=not args.no_pretrained).to(device)
    class_weights = (
        compute_class_weights([s.label_id for s in train_samples], num_classes).to(device)
        if args.use_class_weights
        else None
    )
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(args.epochs, 1))

    run_dir = args.output_dir / args.arch
    run_dir.mkdir(parents=True, exist_ok=True)
    args.eval_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = run_dir / "best_model.pt"

    history: list[dict[str, float]] = []
    best_val_f1 = -1.0
    best_epoch = 0
    epochs_without_improve = 0
    start_time = time.perf_counter()

    logger.info(
        "Training %s | device=%s | classes=%d | train=%d | val=%d | preliminary_subset=%s",
        args.arch,
        device,
        num_classes,
        len(train_samples),
        len(val_samples),
        is_preliminary,
    )

    for epoch in range(1, args.epochs + 1):
        model.train()
        train_loss_sum = 0.0
        train_preds, train_targets = [], []
        for x_batch, y_batch in train_loader:
            x_batch, y_batch = x_batch.to(device), y_batch.to(device)
            optimizer.zero_grad()
            logits = model(x_batch)
            loss = criterion(logits, y_batch)
            loss.backward()
            optimizer.step()

            train_loss_sum += float(loss.item()) * len(y_batch)
            train_preds.extend(logits.argmax(dim=1).detach().cpu().tolist())
            train_targets.extend(y_batch.detach().cpu().tolist())

        scheduler.step()
        train_loss = train_loss_sum / max(len(train_samples), 1)
        train_acc = float(accuracy_score(train_targets, train_preds))

        model.eval()
        val_loss_sum = 0.0
        val_preds, val_targets = [], []
        with torch.no_grad():
            for x_batch, y_batch in val_loader:
                x_batch, y_batch = x_batch.to(device), y_batch.to(device)
                logits = model(x_batch)
                loss = criterion(logits, y_batch)
                val_loss_sum += float(loss.item()) * len(y_batch)
                val_preds.extend(logits.argmax(dim=1).detach().cpu().tolist())
                val_targets.extend(y_batch.detach().cpu().tolist())

        val_loss = val_loss_sum / max(len(val_samples), 1)
        val_acc = float(accuracy_score(val_targets, val_preds))
        val_f1_macro = float(f1_score(val_targets, val_preds, average="macro", zero_division=0))

        row = {
            "epoch": epoch,
            "train_loss": round(train_loss, 5),
            "val_loss": round(val_loss, 5),
            "train_acc": round(train_acc, 5),
            "val_acc": round(val_acc, 5),
            "val_f1_macro": round(val_f1_macro, 5),
        }
        history.append(row)
        logger.info("Epoch %02d/%02d | %s", epoch, args.epochs, row)

        if val_f1_macro > best_val_f1:
            best_val_f1 = val_f1_macro
            best_epoch = epoch
            epochs_without_improve = 0
            torch.save(
                {
                    "arch": args.arch,
                    "num_classes": num_classes,
                    "state_dict": model.state_dict(),
                    "best_epoch": best_epoch,
                    "best_val_f1_macro": best_val_f1,
                    "gradcam_target_layer": get_gradcam_target_layer(args.arch),
                },
                ckpt_path,
            )
        else:
            epochs_without_improve += 1
            if epochs_without_improve >= args.patience:
                logger.info("Early stopping triggered after %d epochs without val macro F1 gain.", args.patience)
                break

    elapsed_sec = round(time.perf_counter() - start_time, 2)
    save_training_curves(history, args.eval_dir, args.arch)

    # Save class mapping & preprocessing/training configs
    (run_dir / "label_mapping.json").write_text(
        json.dumps(
            {
                "label_to_id": label_to_id,
                "id_to_label": {str(k): v for k, v in id_to_label.items()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    config_payload = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "arch": args.arch,
        "pretrained": not args.no_pretrained,
        "num_classes": num_classes,
        "image_size": list(IMAGE_SIZE),
        "normalize_mean": list(IMAGENET_MEAN),
        "normalize_std": list(IMAGENET_STD),
        "gradcam_target_layer": get_gradcam_target_layer(args.arch),
        "device_used": str(device),
        "epochs_requested": args.epochs,
        "epochs_completed": len(history),
        "best_epoch": best_epoch,
        "best_val_f1_macro": round(best_val_f1, 6),
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "weight_decay": args.weight_decay,
        "use_class_weights": args.use_class_weights,
        "seed": args.seed,
        "train_samples": len(train_samples),
        "val_samples": len(val_samples),
        "preliminary_subset": is_preliminary,
        "subset_per_class": args.subset_per_class,
        "training_time_sec": elapsed_sec,
        "checkpoint_path": str(ckpt_path.relative_to(ROOT_DIR)) if ckpt_path.is_relative_to(ROOT_DIR) else str(ckpt_path),
        "checkpoint_size_mb": round(ckpt_path.stat().st_size / (1024 * 1024), 2) if ckpt_path.exists() else None,
        "history": history,
    }
    (run_dir / "training_config.json").write_text(json.dumps(config_payload, indent=2), encoding="utf-8")
    (args.eval_dir / f"{args.arch}_training_config.json").write_text(
        json.dumps(config_payload, indent=2), encoding="utf-8"
    )
    logger.info("Saved best checkpoint to %s (val_f1_macro=%.4f)", ckpt_path, best_val_f1)
    return config_payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train PlantVillage transfer-learning CNN.")
    parser.add_argument(
        "--arch",
        choices=tuple(GRADCAM_TARGET_LAYERS.keys()),
        default="mobilenet_v3_small",
    )
    parser.add_argument("--manifest-dir", type=Path, default=DEFAULT_MANIFEST_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--eval-dir", type=Path, default=DEFAULT_EVAL_DIR)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--patience", type=int, default=4)
    parser.add_argument("--num-workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--use-class-weights", action="store_true")
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument(
        "--subset-per-class",
        type=int,
        default=None,
        help="Optional per-class cap for preliminary tests (clearly flagged in outputs).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        train(parse_args())
    except Exception as exc:
        logger.error("Disease model training failed: %s", exc)
        sys.exit(1)
