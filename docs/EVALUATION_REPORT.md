# SiteGuard AI — Technical Evaluation Report

> **Methodology & Honesty Guarantee:** Every number in this report is measured directly by `evaluation/run_evaluation.py` against local synthetic test suites and persisted database records. No accuracy claims or metrics are fabricated, and synthetic evaluations are never presented as field validation.

## 1. Computer Vision & Multi-Condition Image Quality Gate

- **Active Mode:** `honest_observation_fallback` (`quality-and-human-observation-fallback`)
- **PPE Weights Installed:** `False`
- **PPE Object-Detection Limitation:** PPE object-detection model precision/recall is NOT evaluated because no optional ONNX PPE weights are installed in models/. Quality & uncertainty gate metrics below are real measurements from OpenCV.
- **OpenCV Quality & Uncertainty Gate (n=9 synthetic conditions: normal lighting, low lighting, occlusion, distant/angled partial worker, multi-worker, helmet color variance, blur):**
  - Precision (Degraded Detection): **1.0**
  - Recall (Degraded Detection): **1.0**
  - F1 Score: **1.0**
  - Confusion Matrix: `{'tp_degraded': 4, 'fp_degraded': 0, 'tn_adequate': 5, 'fn_adequate': 0}`
  - Mean Analysis Latency: **26.18 ms/image**

## 2. Deterministic Risk Assessment Engine

- **Test Cases Executed:** 10 (including boundary thresholds & configuration factors)
- **Passed Cases:** 10
- **Deterministic Rule Consistency Rate:** **100.0%**
- **Note:** Uses configurable demonstration matrix; not represented as an officially certified statutory safety standard.

## 3. Hazard-Specific Verification Decision Engine

- **Synthetic Evidence Pairs Evaluated:** 8 (valid PPE, valid electrical w/ LOTO, incomplete electrical, incomplete scaffolding, duplicate photo, unrelated scene, blurry proof)
- **Correct Outcomes (`VERIFIED` / `REJECTED` / `INCONCLUSIVE`):** 8/8 (**100.0%**)
- **Confusion Matrix:** `{"VERIFIED": {"VERIFIED": 3, "REJECTED": 0, "INCONCLUSIVE": 0}, "REJECTED": {"VERIFIED": 0, "REJECTED": 2, "INCONCLUSIVE": 0}, "INCONCLUSIVE": {"VERIFIED": 0, "REJECTED": 0, "INCONCLUSIVE": 3}}`

## 4. Multi-Agent Orchestration & Tool Governance

- **Persisted Agent Executions Observed in DB:** 21 (Failed: 0)
- **Unauthorized Tool Invocation Blocked (`ToolPermissionError`):** `True`
