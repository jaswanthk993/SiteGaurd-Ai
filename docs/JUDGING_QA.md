# SiteGuard AI — Judging Questions & Answers

### 1. How is SiteGuard AI different from a standard PPE detection camera or AI chatbot?
A PPE detector stops at drawing a bounding box, and a chatbot stops at generating text. SiteGuard AI is an end-to-end operational safety platform: every finding enters a human-reviewed lifecycle with deterministic risk scoring, assigned supervisor ownership, SLA deadline tracking, follow-up escalation, before/after verification, mandatory safety-officer closure approval, and an immutable PDF audit trail.

### 2. Why doesn't the system fabricate PPE bounding boxes or confidence scores out of the box?
Because standard COCO weights (`yolov8n.pt`) only detect `person` (not hard hats or vests), and Ultralytics carries AGPL-3.0 licensing. Rather than downloading unverified weights at runtime or faking confidence numbers, SiteGuard AI ships with an honest `VisionPipeline` that computes real OpenCV image quality telemetry, provides a pluggable ONNX PPE adapter (`models/ppe_detector.onnx`), and defaults to an honest human-observation fallback when weights are absent.

### 3. Can an AI agent bypass permissions or auto-close a critical hazard?
No. Every agent executes through a controlled `ToolRegistry` with explicit per-agent tool allowlists and Pydantic I/O validation. Furthermore, `VerificationAgent` can only set an action to `awaiting_verification`, `verification_rejected`, or `inconclusive`. Final closure (`closed_verified`) strictly requires an authorized `Safety Manager` or `Administrator` via an RBAC-protected endpoint.

### 4. Why use deterministic Python math instead of an LLM for risk scoring?
Safety prioritization must be auditable, repeatable, and explainable. An LLM can hallucinate inconsistent numbers. SiteGuard AI computes `Likelihood × Consequence × Exposure × Controls` deterministically in Python against configurable per-site safety rules, and explicitly labels the default matrix as a demonstration configuration rather than a statutory standard.

### 5. How does SiteGuard AI protect worker privacy and dignity?
SiteGuard AI explicitly prohibits facial recognition, continuous CCTV surveillance, and automated worker disciplinary scoring. It supports consent-based inspection photographs, plain-language explanations, and bilingual English/Arabic (`RTL`) worker-friendly reporting so safety remains collaborative and worker-protective.
