# SiteGuard AI — Computer Vision Model Directory

**Important:** SiteGuard AI **never downloads large model weights automatically at runtime**.

## Quick Opt-In Installation (Verified Local ONNX PPE Model)

Run the explicit installer script to download and verify the local CPU ONNX PPE detector:

```powershell
.\backend\.venv\Scripts\python.exe scripts\install_ppe_model.py
```

- **Source:** `https://huggingface.co/mancalazure/construction-ppe-safety` (`best.onnx`, ~12.2 MB)
- **Dataset Attribution:** Roboflow Universe `construction-site-safety` v28 (`CC BY 4.0`)
- **Model Card License:** `CC-BY-4.0` (Base architecture: `YOLOv8n` — note Ultralytics AGPL-3.0 training framework lineage; see `docs/COMPUTER_VISION_MODEL_RESEARCH.md`)
- **Supported Classes (10):** `Hardhat`, `Mask`, `NO-Hardhat`, `NO-Mask`, `NO-Safety Vest`, `Person`, `Safety Cone`, `Safety Vest`, `machinery`, `vehicle`
- **Runtime:** Local CPU via `onnxruntime` (`CPUExecutionProvider`) with OpenCV DNN fallback

## Behavior When Weights Are Absent

If `models/ppe_detector.onnx` is not present:
1. `ImageQualityAnalyzer` executes deterministic OpenCV/Pillow quality metrics (resolution, Laplacian sharpness, brightness, contrast).
2. `PPEObjectDetector` reports `weights_installed: false` and never fabricates bounding boxes or confidence scores (`model_confidence: null`).
3. `HazardObservationProcessor` + `UncertaintyEvaluator` route structured observations to human review.
