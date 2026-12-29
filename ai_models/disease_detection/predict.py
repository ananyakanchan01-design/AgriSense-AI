"""Inference wrapper for trained PlantVillage crop disease detection models.

Never fabricates predictions. Raises clear errors if PyTorch or trained model
checkpoints are not present.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ai_models.disease_detection.dataset import load_label_mapping, validate_image_file
from ai_models.disease_detection.train import (
    DEFAULT_OUTPUT_DIR,
    build_model,
    get_gradcam_target_layer,
    get_transforms,
    select_device,
)


class DiseasePredictor:
    """Loads a real trained CNN checkpoint and runs deterministic image inference."""

    def __init__(
        self,
        arch: str = "mobilenet_v3_small",
        model_dir: Path = DEFAULT_OUTPUT_DIR,
        device: str = "auto",
    ) -> None:
        self.arch = arch
        self.run_dir = model_dir / arch
        self.ckpt_path = self.run_dir / "best_model.pt"
        self.mapping_path = self.run_dir / "label_mapping.json"
        self.config_path = self.run_dir / "training_config.json"
        self.metadata_path = self.run_dir / "model_metadata.json"

        for required in (self.ckpt_path, self.mapping_path):
            if not required.exists():
                raise FileNotFoundError(
                    f"Trained disease model artifact missing: {required}. "
                    "Train the model first using `notebooks/AgriSense_Disease_Training.ipynb` "
                    "(or `ai_models/disease_detection/train.py` on Google Colab GPU)."
                )

        try:
            import torch
            from torchvision import transforms
        except ImportError as exc:
            raise ImportError(
                "PyTorch/torchvision are not installed in this environment. "
                "Install `ai_models/requirements-ml.txt` to run disease image inference."
            ) from exc

        self._torch = torch
        self.device = select_device(device)
        self.label_to_id, self.id_to_label = load_label_mapping(self.mapping_path)
        self.config: dict[str, Any] = (
            json.loads(self.config_path.read_text(encoding="utf-8")) if self.config_path.exists() else {}
        )
        self.metadata: dict[str, Any] = (
            json.loads(self.metadata_path.read_text(encoding="utf-8")) if self.metadata_path.exists() else {}
        )

        # Explicitly support PyTorch 2.6+ checkpoints containing primitive metadata keys
        try:
            ckpt = torch.load(self.ckpt_path, map_location=self.device, weights_only=False)
        except TypeError:
            ckpt = torch.load(self.ckpt_path, map_location=self.device)

        ckpt_arch = str(ckpt.get("arch", self.arch))
        num_classes = int(ckpt.get("num_classes", len(self.id_to_label)))
        self.arch = ckpt_arch
        self.model = build_model(arch=ckpt_arch, num_classes=num_classes, pretrained=False).to(self.device)
        self.model.load_state_dict(ckpt["state_dict"])
        self.model.eval()
        self.gradcam_target_layer = str(
            ckpt.get("gradcam_target_layer")
            or self.metadata.get("gradcam_target_layer")
            or get_gradcam_target_layer(self.arch)
        )
        self.model_version = str(
            self.metadata.get("model_version")
            or self.config.get("model_version")
            or self.config.get("trained_at_utc")
            or "disease_v1"
        )

        # Honor exact preprocessing parameters saved alongside the trained weights
        raw_size = self.metadata.get("image_size") or self.config.get("image_size")
        raw_mean = self.metadata.get("normalize_mean") or self.config.get("normalize_mean")
        raw_std = self.metadata.get("normalize_std") or self.config.get("normalize_std")
        if raw_size and raw_mean and raw_std:
            size_tuple = (int(raw_size[0]), int(raw_size[1]))
            self.eval_transform = transforms.Compose(
                [
                    transforms.Resize(size_tuple),
                    transforms.ToTensor(),
                    transforms.Normalize(mean=tuple(float(v) for v in raw_mean), std=tuple(float(v) for v in raw_std)),
                ]
            )
        else:
            _, self.eval_transform = get_transforms()

    def predict(self, image_path: Path, top_k: int = 3) -> dict[str, Any]:
        """Validate an input image and return top-k predicted disease classes."""
        ok, err, size, mode = validate_image_file(image_path)
        if not ok:
            raise ValueError(f"Invalid input image '{image_path}': {err}")

        from PIL import Image

        with Image.open(image_path) as img:
            tensor = self.eval_transform(img.convert("RGB")).unsqueeze(0).to(self.device)

        t0 = time.perf_counter()
        with self._torch.no_grad():
            logits = self.model(tensor)
            probs = self._torch.softmax(logits, dim=1)[0].cpu()
        latency_ms = (time.perf_counter() - t0) * 1000.0

        k = max(1, min(top_k, len(self.id_to_label)))
        values, indices = self._torch.topk(probs, k=k)
        top_predictions = [
            {
                "class_name": self.id_to_label[int(idx)],
                "class_id": int(idx),
                "confidence": round(float(val), 6),
            }
            for val, idx in zip(values.tolist(), indices.tolist())
        ]

        return {
            "predicted_class": top_predictions[0]["class_name"],
            "confidence": top_predictions[0]["confidence"],
            "top_k": top_predictions,
            "arch": self.arch,
            "model_version": self.model_version,
            "gradcam_target_layer": self.gradcam_target_layer,
            "input_image_size": list(size) if size else None,
            "input_image_mode": mode,
            "inference_time_ms": round(float(latency_ms), 4),
            "disclaimer": "Experimental decision support only; not a certified agronomic diagnosis.",
        }
