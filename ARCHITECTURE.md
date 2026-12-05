# SiteGuard AI — System Architecture

## 1. Architectural Overview

**SiteGuard AI** is a modular, evidence-first construction safety operations platform built around the closed-loop lifecycle:

```
IDENTIFY → UNDERSTAND → ASSESS → ACT → FOLLOW UP → VERIFY → REPORT
```

It separates **deterministic safety logic and authorization**, **modular computer vision**, **multi-agent orchestration**, and **human-in-the-loop governance** into explicit layers so no AI component can bypass safety controls, invent risk scores, or auto-close safety-critical findings.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     React + TypeScript Enterprise UI                    │
│  Executive Dashboard | Sites | Inspections | Evidence | Verification    │
│  Actions | AI Agent Activity | Reports | Users & RBAC | Settings (EN/AR)│
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTPS / REST JSON + Multipart + PDF
┌───────────────────────────────────▼─────────────────────────────────────┐
│                        FastAPI Application Layer                        │
│  Auth (JWT/bcrypt) | RBAC Guards | Pydantic Schemas | Audit Middleware  │
└───┬───────────────┬───────────────────────┬─────────────────────┬───────┘
    │               │                       │                     │
┌───▼──────┐ ┌──────▼──────────┐ ┌──────────▼──────────┐ ┌────────▼──────┐
│ Core Ops │ │ Multi-Agent     │ │ Vision & Evidence   │ │ Reporting &   │
│ Services │ │ Orchestration   │ │ Engine              │ │ Notifications │
│          │ │                 │ │                     │ │               │
│ Sites    │ │ Coordinator     │ │ OpenCV Quality Check│ │ ReportLab PDF │
│ Inspect. │ │ ├─ Inspection   │ │ ONNX PPE Adapter    │ │ PyMuPDF/Docx  │
│ Hazards  │ │ ├─ Hazard Intel │ │ Honest Fallback     │ │ In-App Alerts │
│ Actions  │ │ ├─ Risk Assess  │ │ Before/After Diff   │ │ Audit Trail   │
│ Followup │ │ ├─ Action Agent │ │ SHA-256 Provenance  │ │               │
│          │ │ └─ Verification │ │                     │ │               │
└────┬─────┘ └────────┬────────┘ └──────────┬──────────┘ └───────┬───────┘
     │                │                     │                    │
     └────────────────┴──────────┬──────────┴────────────────────┘
                                 │
              ┌──────────────────▼──────────────────┐
              │   SQLite / PostgreSQL-ready ORM     │
              │   + Local Encrypted/Scoped Storage  │
              │   (storage/evidence, storage/reports│
              └─────────────────────────────────────┘
```

---

## 2. Multi-Agent Orchestration & Tool Governance

### Agent Topology
1. **CoordinatorAgent**: Entry point for workflow triggers (`process_inspection`, `evaluate_hazard`, `propose_action`, `verify_correction`). Validates transitions, prevents duplicate runs via `idempotency_key`, manages retries/timeouts, logs workflow state, and halts at human review gates (`awaiting_human_approval`).
2. **InspectionAgent**: Validates submitted inspections, parses attached PDF/DOCX inspection documents (PyMuPDF / python-docx), links uploaded evidence, and flags missing required fields.
3. **HazardIntelligenceAgent**: Invokes the `VisionPipeline` + inspector text observations, separates *detected object* from *potential safety concern*, calculates image quality flags, communicates uncertainty, and recommends additional evidence if quality is poor.
4. **RiskAssessmentAgent**: Applies the **deterministic Python Risk Engine** against the site's active `SafetyRuleConfiguration`. Never delegates numerical risk scoring to an LLM.
5. **CorrectiveActionAgent**: Translates confirmed findings into structured corrective-action proposals (action description, responsible role, priority, SLA deadline, required verification evidence, escalation conditions) and runs overdue/repeat-hazard follow-up checks.
6. **VerificationAgent**: Compares original hazard evidence with newly submitted corrective evidence using deterministic OpenCV visual comparison + metadata/notes evaluation, returning `VERIFIED`, `REJECTED`, or `INCONCLUSIVE` with structured explanation. Never transitions an action to `closed_verified` without an authorized human safety officer's approval.

### Controlled Tool Registry
- Every backend capability exposed to agents is registered in `ToolRegistry` with:
  - `tool_name`
  - `allowed_agents` (explicit allowlist)
  - `input_schema` (Pydantic model)
  - `output_schema` (Pydantic model)
- Every call records an `AgentToolInvocation` row (`execution_id`, `tool_name`, `status`, `duration_ms`, `input_summary`, `output_summary`, `error_message`).

---

## 3. Computer Vision & Model Licensing Strategy

- **No Runtime Downloads:** The application never downloads model weights automatically at runtime.
- **Default Honest Mode:** Out of the box, `VisionPipeline` executes deterministic OpenCV/Pillow image quality analysis (sharpness via Laplacian variance, luminance, contrast, resolution, SHA-256 hash) and uses `ObservationFallbackAdapter` when no PPE weights exist in `models/`. It explicitly records `confidence=None`, `bounding_box=None`, and `uncertainty_reasons=["No PPE object-detection weights installed in models/"]`.
- **Optional Local Model Weights:** Users can place an Apache-2.0 / MIT-licensed ONNX PPE model (with a `models/ppe_manifest.json` declaring exact class labels and license) into `models/` to enable real local bounding-box detection via OpenCV DNN (`cv2.dnn`) or `onnxruntime`.
- **Computer Vision (`backend/app/vision/pipeline.py`):** `VisionPipeline` coordinates `ImageQualityAnalyzer`, `PPEObjectDetector` (CPU `onnxruntime` / OpenCV DNN), `HazardObservationProcessor`, `UncertaintyEvaluator`, and `EvidenceProvenanceService` (separate annotated previews in `storage/previews/` when detections exist).
- **Hazard-Specific Verification (`backend/app/verification/comparator.py`):** `VerificationDecisionEngine` coordinates `EvidenceQualityEvaluator`, `DuplicateEvidenceDetector`, `SceneConsistencyEvaluator`, `HazardSpecificEvidenceValidator`, and `HumanApprovalGate`.
- **Anti-Fabrication Guardrail:** Standard COCO models (`person` only) cannot be labeled as PPE detectors; the adapter inspects class names from the manifest/model and refuses unsupported hazard claims. See [COMPUTER_VISION_MODEL_RESEARCH.md](file:///c:/Users/siriu/Downloads/SiteGaurd%20AI/docs/COMPUTER_VISION_MODEL_RESEARCH.md).

---

## 4. Database & Storage Design

- **Relational DB:** SQLite (`storage/siteguard.db` by default) accessed via SQLAlchemy 2.0 ORM with UUID string primary keys (`CHAR(36)`), indexed foreign keys, explicit status constraints, and timezone-aware UTC timestamps—portable to PostgreSQL by changing `DATABASE_URL`.
- **Binary Storage:** Uploaded evidence and generated PDFs reside strictly under `storage/evidence/` and `storage/reports/` using server-generated UUID filenames. Original evidence files are immutable (`read-only` provenance verified by `sha256_hash`). Internal absolute OS paths are never returned by API responses.

---

## 5. Security & Privacy Architecture

- **Authentication:** `bcrypt` password hashing + HS256 JWT bearer tokens (secret read from `SITEGUARD_SECRET_KEY` environment variable, never hardcoded in production).
- **RBAC:** Five roles (`Administrator`, `Safety Manager`, `Site Inspector`, `Supervisor`, `Reviewer`) enforced via dependency guards on every endpoint.
- **Privacy by Design:** No facial recognition, no continuous CCTV ingestion, no biometric identifiers, and no automated worker disciplinary scoring.
