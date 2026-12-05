"""
Explicit opt-in installer for local CPU ONNX PPE object-detection weights.
SiteGuard AI NEVER downloads model weights automatically at runtime.

Model Source: https://huggingface.co/mancalazure/construction-ppe-safety
Dataset Attribution: Roboflow Universe construction-site-safety v28 (CC BY 4.0)
Model Card License: CC-BY-4.0 (Base architecture: YOLOv8n - note Ultralytics AGPL-3.0 training framework caveat)
"""
import hashlib
import json
from pathlib import Path
import sys
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
ONNX_URL = "https://huggingface.co/mancalazure/construction-ppe-safety/resolve/main/best.onnx"

MANIFEST = {
    "model_name": "construction-ppe-safety-yolov8n-onnx",
    "model_version": "v28-opset12",
    "source_url": "https://huggingface.co/mancalazure/construction-ppe-safety",
    "dataset_attribution": "Roboflow Universe construction-site-safety v28 (CC BY 4.0)",
    "license": "CC-BY-4.0 (Base YOLOv8n training framework: Ultralytics AGPL-3.0)",
    "input_size": 640,
    "confidence_threshold": 0.30,
    "nms_threshold": 0.45,
    "classes": [
        "Hardhat",
        "Mask",
        "NO-Hardhat",
        "NO-Mask",
        "NO-Safety Vest",
        "Person",
        "Safety Cone",
        "Safety Vest",
        "machinery",
        "vehicle",
    ],
    "hazard_mappings": {
        "no-hardhat": "missing_hard_hat",
        "no-safety vest": "missing_safety_vest",
        "no-mask": "ppe_compliance",
        "hardhat": "ppe_compliance",
        "safety vest": "ppe_compliance",
    },
}


def install_model() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    target = MODELS_DIR / "ppe_detector.onnx"
    manifest_path = MODELS_DIR / "ppe_manifest.json"

    print(f"Downloading {ONNX_URL} -> {target} ...")
    with httpx.stream("GET", ONNX_URL, follow_redirects=True, timeout=60) as resp:
        resp.raise_for_status()
        with target.open("wb") as f:
            for chunk in resp.iter_bytes(chunk_size=65536):
                f.write(chunk)

    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest = {**MANIFEST, "sha256": sha, "size_bytes": target.stat().st_size}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Installed ppe_detector.onnx ({manifest['size_bytes']} bytes, sha256={sha[:16]}...)")
    print(f"Wrote {manifest_path}")


if __name__ == "__main__":
    install_model()
