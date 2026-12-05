# SiteGuard AI — Technical Innovation Report

## 1. Core Architectural Innovation: Accountable Closed-Loop AI
Most construction AI prototypes stop at object detection or ungrounded LLM chat. **SiteGuard AI** introduces a governed, evidence-first multi-agent operations loop:

`IDENTIFY → UNDERSTAND → ASSESS → ACT → FOLLOW UP → VERIFY → HUMAN APPROVAL → REPORT`

## 2. Five Technical Differentiators
1. **Honest Modular Computer Vision (`VisionPipeline`):** Separates `ImageQualityAnalyzer`, `PPEObjectDetector` (CPU ONNX via `onnxruntime` / OpenCV DNN), `HazardObservationProcessor`, `UncertaintyEvaluator`, and `EvidenceProvenanceService`. Refuses to treat generic COCO models as PPE detectors and never fabricates confidence scores or bounding boxes when weights are absent.
2. **Three-Tier Evidence Semantics:** Explicitly distinguishes *Detected Object*, *Potential Safety Concern*, and *Human-Confirmed Safety Finding*.
3. **Deterministic Python Risk Engine (`RiskAssessmentAgent`):** Eliminates LLM numerical hallucinations by computing `Likelihood × Consequence × Exposure × Controls` deterministically against versioned, configurable per-site safety matrices.
4. **Hazard-Specific Verification (`VerificationAgent`):** Combines `EvidenceQualityEvaluator`, `DuplicateEvidenceDetector` (SHA-256 + perceptual dHash), `SceneConsistencyEvaluator` (SSIM, HSV histogram, Canny edges), and `HazardSpecificEvidenceValidator` (different rules for PPE, blocked exits, electrical isolation/LOTO, and scaffolding competent-person tags), bounded by a hard `HumanApprovalGate`.
5. **Permission-Controlled Tool Governance (`ToolRegistry`):** Every agent runs under an explicit tool allowlist, Pydantic I/O contracts, idempotency keys, retries, timeouts, and immutable `AuditEvent` logging.

## 3. Implemented vs. Planned Capabilities
- **Implemented Today:** Full-stack FastAPI + React/TS platform, 21-table SQLAlchemy schema, 5-role RBAC, local OpenCV quality & verification comparison engine, optional ONNX PPE adapter + separate annotated preview rendering, 6-agent orchestration engine, 5 ReportLab PDF report types, English/Arabic RTL UI with Worker-Friendly Reporting Mode, and reproducible evaluation scripts.
- **Planned Extensions (Not Yet Implemented):** Production deployment with an Apache-2.0 fine-tuned RT-DETRv2 PPE ONNX model, PostgreSQL production cutover, optional voice-to-text worker intake, and field pilot validation across active UAE construction sites.

