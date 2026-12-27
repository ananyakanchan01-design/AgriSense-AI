"""Dataset loading, image validation, and PyTorch adapter for PlantVillage.

Designed to work cleanly in two environments:
1. Local CPU development (no PyTorch required): image validation, resizing to 224x224,
   RGB conversion, ImageNet normalization with NumPy, and CSV manifest loading.
2. Google Colab / GPU training (PyTorch installed): lazy-imported `build_torch_dataset()`
   returning a standard `torch.utils.data.Dataset` with optional augmentation.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image, UnidentifiedImageError

IMAGE_SIZE: tuple[int, int] = (224, 224)
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".bmp", ".webp"})
IMAGENET_MEAN: tuple[float, float, float] = (0.485, 0.456, 0.406)
IMAGENET_STD: tuple[float, float, float] = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class ManifestSample:
    image_path: Path
    label_name: str
    label_id: int
    md5_hash: str


def compute_md5(path: Path, chunk_size: int = 65536) -> str:
    digest = hashlib.md5()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def compute_ahash(image_path: Path, hash_size: int = 8) -> str:
    """Compute a lightweight 64-bit average perceptual hash using PIL + NumPy."""
    with Image.open(image_path) as img:
        gray = img.convert("L").resize((hash_size, hash_size), Image.Resampling.BILINEAR)
        arr = np.asarray(gray, dtype=np.float32)
        bits = (arr >= arr.mean()).flatten()
    hex_str = f"{int(''.join('1' if b else '0' for b in bits), 2):0{hash_size * hash_size // 4}x}"
    return hex_str


def validate_image_file(path: Path) -> tuple[bool, str | None, tuple[int, int] | None, str | None]:
    """Verify an image can be opened, decoded, and converted to RGB.

    Returns: (is_valid, error_message, (width, height), mode)
    """
    try:
        with Image.open(path) as img:
            img.verify()
        # Re-open because verify() invalidates the underlying file object
        with Image.open(path) as img:
            img.load()
            size = img.size
            mode = img.mode
            if size[0] <= 0 or size[1] <= 0:
                return False, "Zero image dimension", size, mode
        return True, None, size, mode
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        return False, f"{type(exc).__name__}: {exc}", None, None


def load_and_preprocess_image(
    path: Path,
    image_size: tuple[int, int] = IMAGE_SIZE,
    normalize: bool = True,
) -> np.ndarray:
    """Load an image as RGB, resize to 224x224, scale to [0, 1], and optionally normalize.

    Returns a float32 array in CHW layout: (3, H, W).
    """
    with Image.open(path) as img:
        rgb = img.convert("RGB").resize(image_size, Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.float32) / 255.0

    if normalize:
        mean = np.array(IMAGENET_MEAN, dtype=np.float32).reshape(1, 1, 3)
        std = np.array(IMAGENET_STD, dtype=np.float32).reshape(1, 1, 3)
        arr = (arr - mean) / std

    # Convert HWC -> CHW for PyTorch compatibility
    return np.transpose(arr, (2, 0, 1))


def load_label_mapping(mapping_path: Path) -> tuple[dict[str, int], dict[int, str]]:
    if not mapping_path.exists():
        raise FileNotFoundError(f"Label mapping file not found: {mapping_path}")
    payload = json.loads(mapping_path.read_text(encoding="utf-8"))
    label_to_id = {str(k): int(v) for k, v in payload["label_to_id"].items()}
    id_to_label = {int(k): str(v) for k, v in payload["id_to_label"].items()}
    return label_to_id, id_to_label


def load_manifest_records(
    manifest_csv: Path,
    repo_root: Path | None = None,
) -> list[ManifestSample]:
    """Load a split manifest CSV (`train.csv`, `val.csv`, `test.csv`) into typed samples."""
    if not manifest_csv.exists():
        raise FileNotFoundError(f"Split manifest not found: {manifest_csv}")

    df = pd.read_csv(manifest_csv)
    required = {"image_path", "label_name", "label_id", "md5_hash"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Manifest {manifest_csv} missing columns: {sorted(missing)}")

    samples: list[ManifestSample] = []
    for row in df.itertuples(index=False):
        raw_path = Path(str(row.image_path))
        resolved = (repo_root / raw_path) if (repo_root and not raw_path.is_absolute()) else raw_path
        samples.append(
            ManifestSample(
                image_path=resolved,
                label_name=str(row.label_name),
                label_id=int(row.label_id),
                md5_hash=str(row.md5_hash),
            )
        )
    return samples


def build_torch_dataset(
    manifest_csv: Path,
    repo_root: Path | None = None,
    transform: Any | None = None,
) -> Any:
    """Create a PyTorch Dataset from a manifest CSV.

    Requires `torch` (and optionally `torchvision`). Intended for Colab/GPU training
    or environments where `ai_models/requirements-ml.txt` has been installed.
    """
    try:
        import torch
        from torch.utils.data import Dataset
    except ImportError as exc:
        raise ImportError(
            "PyTorch is not installed in this environment. "
            "Use Google Colab or install `ai_models/requirements-ml.txt` for training."
        ) from exc

    samples = load_manifest_records(manifest_csv, repo_root=repo_root)

    class PlantVillageTorchDataset(Dataset):
        def __init__(self) -> None:
            self.samples = samples
            self.transform = transform

        def __len__(self) -> int:
            return len(self.samples)

        def __getitem__(self, index: int):
            sample = self.samples[index]
            if self.transform is not None:
                with Image.open(sample.image_path) as img:
                    tensor = self.transform(img.convert("RGB"))
            else:
                array = load_and_preprocess_image(sample.image_path, IMAGE_SIZE, normalize=True)
                tensor = torch.from_numpy(array)
            return tensor, sample.label_id

    return PlantVillageTorchDataset()
