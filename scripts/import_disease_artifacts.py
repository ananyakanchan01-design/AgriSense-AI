"""Validate and import trained PlantVillage artifacts exported from Google Colab.

Expects either a ZIP file (`agrisense_<arch>_artifacts.zip`) or an extracted folder
containing all required production artifacts:
- best_model.pt
- label_mapping.json
- training_config.json
- model_metadata.json
- evaluation_metrics.json
- classification_report.json
- confusion_matrix.png (optional chart copied to evaluation/confusion_matrices/)
- training_curves.png (optional)
- gradcam_examples/*.png (optional)

Usage:
    .venv/bin/python scripts/import_disease_artifacts.py ~/Downloads/agrisense_mobilenet_v3_small_artifacts.zip
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
REQUIRED_MODEL_FILES = (
    "best_model.pt",
    "label_mapping.json",
    "training_config.json",
    "model_metadata.json",
)
REQUIRED_EVAL_FILES = (
    "evaluation_metrics.json",
    "classification_report.json",
)


def validate_metadata_json(src_dir: Path) -> dict:
    meta_path = src_dir / "model_metadata.json"
    label_path = src_dir / "label_mapping.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    labels = json.loads(label_path.read_text(encoding="utf-8"))

    required_meta_keys = (
        "arch",
        "model_version",
        "image_size",
        "normalize_mean",
        "normalize_std",
        "num_classes",
        "gradcam_target_layer",
        "dataset_source",
        "evaluation_metrics",
    )
    missing_keys = [k for k in required_meta_keys if k not in meta]
    if missing_keys:
        raise ValueError(f"model_metadata.json missing required keys: {missing_keys}")

    label_count = len(labels.get("label_to_id", {}))
    if label_count != int(meta["num_classes"]):
        raise ValueError(
            f"Class count mismatch: model_metadata num_classes={meta['num_classes']} "
            f"vs label_mapping count={label_count}"
        )
    return meta


def locate_artifact_root(extracted: Path) -> Path:
    if (extracted / "best_model.pt").exists():
        return extracted
    for candidate in extracted.rglob("best_model.pt"):
        return candidate.parent
    raise FileNotFoundError(f"Could not locate best_model.pt inside {extracted}")


def import_artifacts(source: Path, repo_root: Path = ROOT_DIR) -> dict[str, str]:
    if not source.exists():
        raise FileNotFoundError(f"Artifact source not found: {source}")

    tmp_dir: Path | None = None
    try:
        if source.is_file() and source.suffix.lower() == ".zip":
            tmp_dir = Path(tempfile.mkdtemp(prefix="agrisense_import_"))
            with zipfile.ZipFile(source, "r") as zf:
                zf.extractall(tmp_dir)
            src_root = locate_artifact_root(tmp_dir)
        elif source.is_dir():
            src_root = locate_artifact_root(source)
        else:
            raise ValueError(f"Source must be a .zip file or directory, got: {source}")

        for fname in (*REQUIRED_MODEL_FILES, *REQUIRED_EVAL_FILES):
            fpath = src_root / fname
            if not fpath.exists() or fpath.stat().st_size == 0:
                raise FileNotFoundError(f"Missing or empty required artifact: {fname}")

        meta = validate_metadata_json(src_root)
        arch = str(meta["arch"])

        model_dest = repo_root / "storage" / "models" / "disease_detection" / arch
        eval_dest = repo_root / "evaluation" / "disease_metrics"
        cm_dest = repo_root / "evaluation" / "confusion_matrices"
        gradcam_dest = repo_root / "evaluation" / "gradcam_examples"

        for d in (model_dest, eval_dest, cm_dest):
            d.mkdir(parents=True, exist_ok=True)

        for fname in REQUIRED_MODEL_FILES:
            shutil.copy2(src_root / fname, model_dest / fname)
        for fname in REQUIRED_EVAL_FILES:
            shutil.copy2(src_root / fname, eval_dest / f"{arch}_{fname}")

        for optional_png, dest_dir, out_name in (
            ("confusion_matrix.png", cm_dest, f"disease_{arch}_test_cm.png"),
            ("training_curves.png", eval_dest, f"{arch}_training_curves.png"),
            ("per_class_f1.png", eval_dest, f"{arch}_per_class_f1.png"),
        ):
            opt_path = src_root / optional_png
            if opt_path.exists():
                shutil.copy2(opt_path, dest_dir / out_name)

        gc_src = src_root / "gradcam_examples"
        if gc_src.is_dir():
            gradcam_dest.mkdir(parents=True, exist_ok=True)
            for img_file in gc_src.glob("*.png"):
                shutil.copy2(img_file, gradcam_dest / img_file.name)

        return {
            "arch": arch,
            "model_version": str(meta["model_version"]),
            "num_classes": str(meta["num_classes"]),
            "model_dest": str(model_dest),
            "eval_dest": str(eval_dest),
        }
    finally:
        if tmp_dir is not None and tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and import Colab disease model artifacts.")
    parser.add_argument("source", type=Path, help="Path to exported .zip file or folder.")
    args = parser.parse_args()

    try:
        result = import_artifacts(args.source)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"status": "imported", **result}, indent=2))
    print(
        "\nNext steps:\n"
        "1. Install PyTorch + torchvision in .venv (for real CPU inference & Grad-CAM).\n"
        "2. Restart FastAPI backend; check GET /api/v1/models/status.\n"
        "3. Run .venv/bin/pytest -v tests backend/tests"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
