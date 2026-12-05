# SiteGuard AI — Computer Vision Model & Licensing Research

## 1. Purpose
Automated construction PPE detection requires verified weights whose **training classes**, **dataset provenance**, and **software/model licenses** genuinely match construction safety operations on local CPU hardware without runtime downloads or legal ambiguity.

## 2. Evaluated Model & Dataset Candidates

| Candidate | Architecture | Training Classes | License & Provenance | Local CPU / ONNX | Verdict for SiteGuard AI |
|---|---|---|---|---|---|
| **Ultralytics YOLOv8 / YOLO11 (COCO)** | CNN Single-Stage | 80 COCO classes (`person`, `car`, etc.) — **no hard hat or vest classes** | **AGPL-3.0** (requires open-sourcing commercial apps or purchasing enterprise license) | Yes (ONNX / PyTorch) | **Rejected:** Does not detect PPE; AGPL-3.0 incompatible with unrestricted enterprise deployment. |
| **RT-DETRv2 / RF-DETR** fine-tuned on **Roboflow Construction Site Safety** | Real-Time Detection Transformer | `Hardhat`, `NO-Hardhat`, `Safety Vest`, `NO-Safety Vest`, `Person`, `Mask`, `NO-Mask`, `Safety Cone`, `Machinery` | Architecture: **Apache-2.0**; Dataset: **CC BY 4.0** | Yes (`onnxruntime` CPU / OpenCV DNN, 640×640) | **Recommended Primary Target:** Permissive license, explicit PPE & violation classes, native ONNX export. |
| **Qualcomm AI Hub `PPE-Detection` (`gear_guard_net`)** | Lightweight Edge CNN | Safety hardhats, safety vests, gear compliance | Framework: **BSD-3-Clause**; Model asset terms: Qualcomm AI Hub Model License | Yes (ONNX on Hugging Face `qualcomm/PPE-Detection`) | **Supported via ONNX Adapter:** Usable once asset license terms are verified and placed in `models/`. |
| **Built-in OpenCV Quality + Observation Fallback** | Deterministic CV (`Laplacian`, HSV/luma, Canny) + Rule Text Processor | Image sharpness, lighting, contrast, resolution, SHA-256 provenance | **Apache-2.0 / Built-in** | Yes (<35ms CPU, zero weights needed) | **Active Default:** Guarantees honest operation with zero fabricated bounding boxes or fake confidence scores. |

## 3. Architectural Policy Enforced in `VisionPipeline`
1. **No Automatic Runtime Downloads.**
2. **Manifest Verification:** `PPEObjectDetector` reads `models/ppe_manifest.json` and rejects generic models whose declared classes lack PPE tokens.
3. **Detection vs. Confirmation Separation:** Outputs are staged as `potential_concern` and require human `Reviewer` confirmation.
4. **No Fabricated Predictions:** When weights are absent, `model_confidence` and `bounding_box` remain `null`, and no annotated preview is generated.
