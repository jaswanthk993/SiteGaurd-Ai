# SiteGuard AI — Technical Evaluation Report

> **Methodology & Honesty Guarantee:** Every number in this report is measured directly by `evaluation/run_evaluation.py` against local synthetic test suites and persisted database records. No accuracy claims or metrics are fabricated.

## 1. Computer Vision & Image Quality Pipeline

- **Active Mode:** `honest_observation_fallback` (`quality-and-human-observation-fallback`)
- **PPE Weights Installed:** `False`
- **PPE Object-Detection Limitation:** PPE object-detection model precision/recall is NOT evaluated because no optional ONNX PPE weights are installed in models/. Quality gate metrics below are real measurements from OpenCV.
- **OpenCV Image Quality Gate (n=6 synthetic images):**
  - Precision (Degraded Detection): **1.0**
  - Recall (Degraded Detection): **1.0**
  - F1 Score: **1.0**
  - Confusion Matrix: `{'tp_degraded': 3, 'fp_degraded': 0, 'tn_adequate': 3, 'fn_adequate': 0}`
  - Mean Quality + Pipeline Analysis Time: **26.28 ms/image**

## 2. Deterministic Risk Assessment Engine

- **Test Cases Executed:** 8
- **Passed Cases:** 8
- **Deterministic Rule Consistency Rate:** **100.0%**
- **Note:** Uses configurable demonstration matrix; not represented as an officially certified statutory safety standard.

## 3. Verification Before/After Evidence Comparator

- **Synthetic Evidence Pairs Evaluated:** 5
- **Correct Outcomes (`VERIFIED` / `REJECTED` / `INCONCLUSIVE`):** 5/5 (**100.0%**)
- **Confusion Matrix:** `{"VERIFIED": {"VERIFIED": 2, "REJECTED": 0, "INCONCLUSIVE": 0}, "REJECTED": {"VERIFIED": 0, "REJECTED": 2, "INCONCLUSIVE": 0}, "INCONCLUSIVE": {"VERIFIED": 0, "REJECTED": 0, "INCONCLUSIVE": 1}}`

## 4. Multi-Agent Orchestration & Tool Governance

- **Persisted Agent Executions Observed in DB:** 21 (Failed: 0)
- **Unauthorized Tool Invocation Blocked (`ToolPermissionError`):** `True`
