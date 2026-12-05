# SiteGuard AI — Computer Vision Model Directory

**Important:** SiteGuard AI **never downloads large model weights automatically at runtime**.

Out of the box, the application runs:
1. **OpenCV + Pillow Image Quality & Provenance Analyzer** (resolution, Laplacian blur/sharpness, luminance, contrast, SHA-256 hash).
2. **Honest Observation Fallback Adapter** — does **not** fabricate bounding boxes or confidence scores when PPE model weights are absent.

## Adding Optional Local PPE Detection Weights

To enable local bounding-box PPE detection without external cloud APIs:

1. Obtain an openly licensed PPE object-detection ONNX model (for example, an **Apache-2.0** or **MIT** licensed YOLOv8/YOLO-NAS PPE ONNX export trained on hard hats / safety vests).
   - *Note on licenses:* Standard Ultralytics `.pt` weights/library use AGPL-3.0 unless commercially licensed, and standard COCO weights (`person`, `car`, etc.) do **not** detect hard hats or safety vests.
2. Save the ONNX file as `models/ppe_detector.onnx`.
3. Create `models/ppe_manifest.json` declaring exact classes, input size, and license:

```json
{
  "model_name": "custom-ppe-onnx",
  "model_version": "1.0.0",
  "license": "Apache-2.0",
  "input_size": 640,
  "confidence_threshold": 0.35,
  "nms_threshold": 0.45,
  "classes": [
    "helmet",
    "no-helmet",
    "vest",
    "no-vest",
    "person"
  ],
  "hazard_mappings": {
    "no-helmet": "missing_hard_hat",
    "no-vest": "missing_safety_vest"
  }
}
```

SiteGuard AI's `VisionPipeline` automatically detects `models/ppe_detector.onnx` + `models/ppe_manifest.json` on startup via OpenCV DNN (`cv2.dnn.readNetFromONNX`) without requiring PyTorch or Ultralytics at runtime, and validates that declared classes actually support PPE before reporting PPE detections.
