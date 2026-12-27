"""Inspect local hardware and ML library availability for AgriSense AI.

Usage:
    .venv/bin/python scripts/check_hardware.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def get_ram_gb() -> float | None:
    try:
        if sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            return round(int(out) / (1024**3), 2)
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            return round((pages * page_size) / (1024**3), 2)
    except Exception:
        return None
    return None


def get_cpu_brand() -> str:
    try:
        if sys.platform == "darwin":
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    except Exception:
        pass
    return platform.processor() or "unknown"


def check_library(name: str) -> dict[str, Any]:
    spec = importlib.util.find_spec(name)
    if spec is None:
        return {"installed": False, "version": None}
    try:
        mod = __import__(name)
        return {"installed": True, "version": getattr(mod, "__version__", "unknown")}
    except Exception as exc:
        return {"installed": True, "version": None, "import_error": str(exc)}


def detect_torch_device() -> str:
    if importlib.util.find_spec("torch") is None:
        return "torch-not-installed"
    try:
        import torch

        if torch.cuda.is_available():
            return f"cuda ({torch.cuda.get_device_name(0)})"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps (Apple Silicon)"
        return "cpu"
    except Exception as exc:
        return f"error ({exc})"


def main() -> int:
    disk = shutil.disk_usage(Path.cwd())
    report = {
        "os": platform.platform(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "cpu": get_cpu_brand(),
        "logical_cores": os.cpu_count(),
        "ram_gb": get_ram_gb(),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "compute_device": detect_torch_device(),
        "libraries": {
            pkg: check_library(pkg)
            for pkg in ("sklearn", "xgboost", "pandas", "numpy", "matplotlib", "joblib", "PIL", "torch", "torchvision")
        },
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
