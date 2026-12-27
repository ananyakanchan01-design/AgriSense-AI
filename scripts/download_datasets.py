"""Helper script to verify, download (when configured), or guide manual dataset setup.

Never prints or stores API tokens/passwords. Safe to commit to Git.

Usage:
    .venv/bin/python scripts/download_datasets.py --dataset all
    .venv/bin/python scripts/download_datasets.py --dataset crop
    .venv/bin/python scripts/download_datasets.py --dataset plantvillage --plantvillage-source github-sparse
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "datasets" / "raw"
CROP_CSV_TARGET = RAW_DIR / "Crop_recommendation.csv"
PLANTVILLAGE_DIR = RAW_DIR / "plantvillage"
PLANTVILLAGE_REPO = "https://github.com/spmohanty/plantvillage-dataset.git"
KAGGLE_CROP_SLUG = "atharvaingle/crop-recommendation-dataset"

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def has_kaggle_credentials() -> bool:
    kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
    if kaggle_json.exists():
        return True
    return bool(os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"))


def print_crop_manual_instructions() -> None:
    print(
        "\n--- Manual Download: Crop Recommendation Dataset ---\n"
        "1. Open: https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset\n"
        "2. Sign in to Kaggle and click 'Download' (downloads archive.zip).\n"
        "3. Unzip it and move 'Crop_recommendation.csv' to:\n"
        f"   {CROP_CSV_TARGET}\n"
        "4. Verify with:\n"
        "   .venv/bin/python scripts/inspect_datasets.py\n"
        "   (Never paste or commit Kaggle API tokens into this repo or chat.)\n"
    )


def print_plantvillage_manual_instructions() -> None:
    print(
        "\n--- Manual / Colab Setup: PlantVillage Dataset (color subset recommended) ---\n"
        "Option A (Local sparse clone of color images only, ~800 MB-1.5 GB):\n"
        "   .venv/bin/python scripts/download_datasets.py --dataset plantvillage "
        "--plantvillage-source github-sparse\n\n"
        "Option B (Manual download from GitHub or Hugging Face):\n"
        "   - GitHub: https://github.com/spmohanty/plantvillage-dataset (copy raw/color/* folders)\n"
        "   - Hugging Face: https://huggingface.co/datasets/mohanty/PlantVillage\n"
        f"   Place class subdirectories directly under:\n   {PLANTVILLAGE_DIR}\n"
        "   Expected layout: datasets/raw/plantvillage/<class_name>/*.jpg\n\n"
        "Option C (Recommended for CNN training on low-RAM CPU laptops):\n"
        "   Download directly inside Google Colab (free GPU) and run our preprocessing/training\n"
        "   scripts there, then copy measured evaluation JSONs & model weights back locally.\n"
    )


def setup_crop_dataset(attempt_download: bool) -> bool:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if CROP_CSV_TARGET.exists():
        logger.info("Crop Recommendation CSV already present: %s", CROP_CSV_TARGET)
        return True

    if attempt_download and shutil.which("kaggle") and has_kaggle_credentials():
        logger.info("Kaggle CLI and credentials detected. Downloading %s ...", KAGGLE_CROP_SLUG)
        try:
            subprocess.run(
                [
                    "kaggle",
                    "datasets",
                    "download",
                    "-d",
                    KAGGLE_CROP_SLUG,
                    "-p",
                    str(RAW_DIR),
                    "--unzip",
                ],
                check=True,
            )
            if CROP_CSV_TARGET.exists():
                logger.info("Downloaded successfully: %s", CROP_CSV_TARGET)
                return True
            logger.warning("Download finished but expected file not found at %s", CROP_CSV_TARGET)
        except subprocess.CalledProcessError as exc:
            logger.error("Kaggle CLI download failed (exit code %d).", exc.returncode)
    elif attempt_download:
        logger.info(
            "Kaggle CLI not installed or credentials not configured locally; "
            "falling back to manual download instructions."
        )

    print_crop_manual_instructions()
    return False


def detect_plantvillage_root() -> Path | None:
    if not PLANTVILLAGE_DIR.exists():
        return None
    for candidate in (
        PLANTVILLAGE_DIR / "raw" / "color",
        PLANTVILLAGE_DIR / "color",
        PLANTVILLAGE_DIR,
    ):
        if candidate.exists():
            subdirs = [p for p in candidate.iterdir() if p.is_dir() and not p.name.startswith(".")]
            if len(subdirs) >= 2:
                return candidate
    return None


def setup_plantvillage_dataset(source: str) -> bool:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    existing = detect_plantvillage_root()
    if existing is not None:
        class_count = sum(1 for p in existing.iterdir() if p.is_dir() and not p.name.startswith("."))
        logger.info("PlantVillage already present at %s (%d class folders).", existing, class_count)
        return True

    if source == "github-sparse":
        if not shutil.which("git"):
            logger.error("Git is required for github-sparse download.")
            return False
        clone_dir = RAW_DIR / "_plantvillage_repo"
        if clone_dir.exists():
            logger.error("Temp clone directory already exists: %s (remove it first to retry).", clone_dir)
            return False
        logger.info("Sparse-cloning raw/color from %s (this may take several minutes)...", PLANTVILLAGE_REPO)
        try:
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--depth",
                    "1",
                    "--filter=blob:none",
                    "--sparse",
                    PLANTVILLAGE_REPO,
                    str(clone_dir),
                ],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(clone_dir), "sparse-checkout", "set", "raw/color"],
                check=True,
            )
            color_src = clone_dir / "raw" / "color"
            if not color_src.exists():
                raise RuntimeError(f"Expected sparse folder not found: {color_src}")
            PLANTVILLAGE_DIR.mkdir(parents=True, exist_ok=True)
            for item in color_src.iterdir():
                if item.is_dir():
                    shutil.move(str(item), str(PLANTVILLAGE_DIR / item.name))
            shutil.rmtree(clone_dir)
            logger.info("PlantVillage color subset ready at: %s", PLANTVILLAGE_DIR)
            return True
        except Exception as exc:
            logger.error("PlantVillage sparse download failed: %s", exc)
            return False

    print_plantvillage_manual_instructions()
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify or acquire AgriSense AI datasets.")
    parser.add_argument(
        "--dataset",
        choices=("all", "crop", "plantvillage"),
        default="all",
        help="Which dataset to check/setup.",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Only check presence and print manual instructions; do not run network commands.",
    )
    parser.add_argument(
        "--plantvillage-source",
        choices=("manual", "github-sparse"),
        default="manual",
        help="Use 'github-sparse' to clone PlantVillage raw/color locally; default prints instructions.",
    )
    args = parser.parse_args()

    ok = True
    if args.dataset in ("all", "crop"):
        ok = setup_crop_dataset(attempt_download=not args.no_download) and ok
    if args.dataset in ("all", "plantvillage"):
        source = "manual" if args.no_download else args.plantvillage_source
        ok = setup_plantvillage_dataset(source=source) and ok

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
