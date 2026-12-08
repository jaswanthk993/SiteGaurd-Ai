# SiteGuard AI

**Autonomous Construction Safety, Hazard Intelligence, and Verified Corrective-Action Platform**

> **From Hazard Detection to Verified Prevention**  
> Built for the **Dubai AI Agent Competition 2026 — Best Societal AI Agent**

[![Backend Tests](https://img.shields.io/badge/backend%20pytest-11%20passed-059669)](#verified-test--evaluation-results)
[![Frontend Tests](https://img.shields.io/badge/frontend%20vitest-4%20passed-059669)](#verified-test--evaluation-results)
[![License & Privacy](https://img.shields.io/badge/privacy-zero%20facial%20recognition-1e3a5f)](#societal-impact--human-centered-ethics)
[![Local First](https://img.shields.io/badge/deployment-local--first%20CPU%20ready-0f2942)](#quick-start-local-setup)

---

## Executive Summary

**SiteGuard AI** is a human-supervised, evidence-first multi-agent safety operations platform designed to protect construction workers by closing the gap between **finding a workplace hazard** and **verifying with proof that it was actually fixed**.

```text
IDENTIFY  →  UNDERSTAND  →  ASSESS  →  ACT  →  FOLLOW UP  →  VERIFY  →  HUMAN APPROVAL  →  REPORT
```

Unlike generic PPE camera demos or standalone AI chatbots, SiteGuard AI operates as a complete, auditable Environmental, Health, and Safety (EHS) prevention workflow:
- Every potential finding is tied to immutable SHA-256 evidence and explicit uncertainty telemetry.
- Every confirmed finding receives a deterministic risk score, an accountable supervisor owner, and an SLA deadline.
- Every corrective claim is evaluated against **hazard-specific verification rules** and **cannot be closed without authorized human Safety Manager approval**.

*(Decision-Support Boundary: SiteGuard AI is an operational decision-support system. It never claims AI can independently guarantee construction-site safety or replace certified human safety officers.)*

---

## Why SiteGuard AI Matters

Construction remains one of the world's highest-risk industries for preventable fatalities and severe injuries—falls from height, struck-by PPE gaps, unstable scaffolding, blocked egress routes, and exposed electrical hazards.

On real multi-contractor sites, inspections rarely fail because hazards go unseen. **They fail in the accountability gap after inspection:**
1. Photos sit in disconnected spreadsheets or chat groups with no named owner.
2. High-severity hazards share the same queue as minor housekeeping notes because risk is scored inconsistently.
3. Supervisors mark tasks "done" without verifiable before/after proof—or re-upload old photos.
4. Frontline workers face complex English-only forms filled with technical jargon, discouraging early hazard reporting.

SiteGuard AI addresses this societal challenge directly:
- **Worker-Friendly Reporting Mode:** A 3-step visual intake (select zone, tap plain-language hazard tile, attach photo) requiring zero AI terminology.
- **Bilingual English & Arabic (`RTL`) Interface:** Accessible to diverse site crews and safety engineers across the UAE and MENA region.
- **Privacy & Worker Dignity by Design:** Zero facial recognition, zero biometric tracking, zero continuous CCTV surveillance, and zero automated disciplinary scoring.

---

## Why SiteGuard AI Wins *Best Societal AI Agent*

| Competition Criterion | How SiteGuard AI Delivers Real, Verifiable Substance |
|---|---|
| **Real Societal Impact** | Protects frontline workers by enforcing hazard-to-owner accountability, SLA deadline tracking, overdue escalation, and verified remediation closures—measured live via 7 database-backed societal indicators. |
| **True Multi-Agent Collaboration** | 6 specialized agents (`CoordinatorAgent`, `InspectionAgent`, `HazardIntelligenceAgent`, `RiskAssessmentAgent`, `CorrectiveActionAgent`, `VerificationAgent`) + `ReportingService` execute real backend tools through a permission-checked `ToolRegistry`—not disconnected chatbots. |
| **Scientific & Engineering Honesty** | Refuses to treat generic COCO models as PPE detectors, never fabricates bounding boxes or confidence scores when ONNX PPE weights are absent, and never uses LLMs to invent numerical risk scores. |
| **Hazard-Specific Verification** | `VerificationAgent` rejects byte-identical/near-identical duplicate uploads and unrelated scenes, flags blurry proof as `INCONCLUSIVE`, and enforces category-specific requirements (e.g., electrical isolation/LOTO attestation, scaffolding competent-person tags). |
| **Human-in-the-Loop Governance** | Hard separation of duties: Supervisors cannot self-approve closures, `VerificationAgent` cannot auto-close safety findings (`HumanApprovalGate`), and `INCONCLUSIVE` closures are blocked without explicit officer override. |
| **Complete Observability & Auditability** | Every agent execution (`execution_id`, `parent_execution_id`, duration, input/output payloads, retries), tool call, and state transition is persisted and exportable across 5 ReportLab PDF audit reports. |

---

## System Architecture

```mermaid
flowchart TB
    UI["React + TypeScript Enterprise UI (16 Modules, EN / AR RTL)"]
    API["FastAPI REST Layer (PyJWT Auth + 5-Role RBAC + Audit Middleware)"]

    subgraph ORCH["Multi-Agent Orchestration Engine + Controlled ToolRegistry"]
        COORD["CoordinatorAgent (Idempotency, Retries, Timeouts, Gates)"]
        INSP["InspectionAgent"]
        HAZ["HazardIntelligenceAgent"]
        RISK["RiskAssessmentAgent"]
        ACT["CorrectiveActionAgent"]
        VER["VerificationAgent"]
        COORD --> INSP
        COORD --> HAZ
        COORD --> RISK
        COORD --> ACT
        COORD --> VER
    end

    subgraph ENGINES["Deterministic & Modular Domain Engines"]
        CV["VisionPipeline (OpenCV Quality, Optional ONNX PPE, Previews)"]
        RE["Deterministic Python Risk Engine (L x C x E x Controls)"]
        VE["VerificationDecisionEngine (Duplicate, Scene, Hazard-Specific)"]
        PDF["ReportingService (ReportLab 5 PDF Types + PyMuPDF / DOCX)"]
    end

    DB[("SQLite / PostgreSQL-Ready ORM (21 Tables) + Immutable Storage")]

    UI --> API
    API --> COORD
    API --> PDF
    HAZ --> CV
    RISK --> RE
    VER --> VE
    ORCH --> DB
    ENGINES --> DB
```

---

## End-to-End Safety Workflows

### 1. Closed-Loop Hazard-to-Verified-Closure Workflow

```mermaid
flowchart LR
    S1["1. Inspection Created + Evidence Uploaded"] --> S2["2. InspectionAgent & VisionPipeline"]
    S2 --> S3["3. HazardIntelligenceAgent (Potential Concern + Uncertainty)"]
    S3 --> S4["4. RiskAssessmentAgent (Deterministic Score & SLA)"]
    S4 --> G1{"5. Human Reviewer Gate"}
    G1 -- "Rejected / Clarify" --> S1
    G1 -- "Confirmed Finding" --> S6["6. CorrectiveActionAgent Proposes Action"]
    S6 --> S7["7. Safety Manager Approves & Assigns Supervisor"]
    S7 --> S8["8. Deadline Tracking & Overdue Follow-Up Sweep"]
    S8 --> S9["9. Supervisor Uploads Corrective Proof"]
    S9 --> S10["10. VerificationAgent (Duplicate + Scene + Hazard Rules)"]
    S10 -- "REJECTED / INCONCLUSIVE" --> S9
    S10 -- "VERIFIED" --> G2{"11. Safety Officer Closure Gate"}
    G2 -- "Approved" --> S12["12. Closed Verified + PDF Audit Report"]
```

### 2. Modular Computer Vision Pipeline (`backend/app/vision/pipeline.py`)

```text
VisionPipeline
 ├── ImageQualityAnalyzer      → Resolution, Laplacian sharpness, brightness, contrast
 ├── PPEObjectDetector         → Optional local CPU ONNX (onnxruntime / OpenCV DNN + NMS)
 ├── HazardObservationProcessor→ Structured fallback mapping from inspector observations
 ├── UncertaintyEvaluator      → Explicit limitations (blur, lighting, occlusion, missing weights)
 └── EvidenceProvenanceService → SHA-256 hashing & separate annotated previews (storage/previews/)
```

- **Honest Modular Computer Vision:** Real OpenCV/Pillow image quality telemetry, opt-in local CPU ONNX PPE detector (`scripts/install_ppe_model.py` → `construction-ppe-safety-yolov8n-onnx`, 10 classes via `onnxruntime`), and automatic observation fallback when weights are absent.

### 3. Hazard-Specific Verification Architecture (`backend/app/verification/comparator.py`)

```text
VerificationAgent
 ├── EvidenceQualityEvaluator        → Rejects blurry / low-res proof as INCONCLUSIVE
 ├── DuplicateEvidenceDetector       → Rejects exact SHA-256 & near-identical re-uploads
 ├── SceneConsistencyEvaluator       → SSIM, HSV histogram correlation, dHash, Canny edge delta
 ├── HazardSpecificEvidenceValidator → Enforces category rules (PPE, Electrical LOTO, Scaffolding, Exits)
 ├── VerificationDecisionEngine      → Outputs VERIFIED | REJECTED | INCONCLUSIVE + requests
 └── HumanApprovalGate               → Blocks autonomous closure; requires Safety Manager / Admin
```

### 4. Multi-Agent Collaboration & Tool-Governed Workflows

SiteGuard AI uses a central `AgentOrchestrator` (`backend/app/orchestration/engine.py`) and a permission-checked `ToolRegistry` (`backend/app/orchestration/registry.py`) so every agent executes real, validated backend operations rather than open-ended chat responses.

#### Agent-to-Agent Handoff Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Inspector
    participant Coord as CoordinatorAgent
    participant Insp as InspectionAgent
    participant Haz as HazardIntelligenceAgent
    participant Risk as RiskAssessmentAgent
    actor Reviewer
    participant Act as CorrectiveActionAgent
    actor Supervisor
    participant Ver as VerificationAgent
    actor Manager as Safety Manager

    Inspector->>Coord: Submit inspection (idempotency_key)
    Coord->>Insp: validate_inspection
    Insp-->>Coord: InspectionAgentOutput (evidence & missing fields)
    Coord->>Haz: analyze_inspection_evidence
    Haz->>Haz: analyze_evidence_vision + analyze_repeat_hazard_history + create_hazard_record
    Haz-->>Coord: HazardIntelligenceOutput (status: awaiting_human_approval)
    Coord->>Risk: evaluate_hazard_risk
    Risk->>Risk: compute_deterministic_risk (Python L x C x E x Controls)
    Risk-->>Coord: RiskAssessmentAgentOutput
    Coord-->>Reviewer: Notify potential hazard awaiting human review

    Reviewer->>Act: Confirm finding -> trigger propose_corrective_action
    Act->>Act: analyze_repeat_hazard_history + propose_corrective_action
    Act-->>Manager: CorrectiveActionAgentOutput (status: awaiting_human_approval)
    Manager->>Supervisor: Approve & assign corrective action with SLA deadline

    Supervisor->>Ver: Upload corrective proof -> verify_corrective_evidence
    Ver->>Ver: compare_before_after_evidence (Quality + Duplicate + Scene + Hazard Rules)
    Ver-->>Manager: VerificationAgentOutput (VERIFIED / REJECTED / INCONCLUSIVE)
    Manager->>Manager: HumanApprovalGate -> closure_approved & PDF audit export
```

#### Agent Responsibilities, Controlled Tools & Contracts

| Agent | Trigger & Workflow Role | Allowed Tools (`ToolRegistry`) | Structured Output Contract | Governance & Recovery |
|---|---|---|---|---|
| **CoordinatorAgent** | Orchestrates inspection, proposal, and verification pipelines; manages parent-child `workflow_id` & transitions | `notify_roles`, `record_followup` | Workflow state JSON + child execution IDs | Enforces `idempotency_key`, halts at human gates (`awaiting_human_approval`), preserves partial records on failure |
| **InspectionAgent** | Validates submitted inspections, checks missing observations/evidence, verifies PDF/DOCX text extracts | *(Read-only inspection validation)* | `InspectionAgentOutput` | Flags incomplete inspections without silently dropping observations |
| **HazardIntelligenceAgent** | Runs `VisionPipeline`, queries historical repeat hazards, creates potential hazard records & notifies reviewers | `analyze_evidence_vision`, `analyze_repeat_hazard_history`, `create_hazard_record`, `notify_roles` | `HazardIntelligenceOutput` | Cannot auto-confirm findings; always stages as `potential_concern` with uncertainty disclosure |
| **RiskAssessmentAgent** | Computes deterministic Python risk scores (`Likelihood × Consequence × Exposure × Controls`) from site rules | `compute_deterministic_risk` | `RiskAssessmentAgentOutput` | Zero LLM numerical scoring; matrix version & factors persisted for audit |
| **CorrectiveActionAgent** | Converts confirmed hazards into owned, deadline-bound actions; escalates repeat patterns; runs overdue sweeps | `analyze_repeat_hazard_history`, `propose_corrective_action`, `record_followup`, `notify_roles` | `CorrectiveActionAgentOutput` | Requires human-confirmed hazard; deduplicates 6h overdue alerts; requires manager assignment |
| **VerificationAgent** | Runs `VerificationDecisionEngine` on before/after evidence + hazard-specific rules (`VERIFIED` / `REJECTED` / `INCONCLUSIVE`) | `compare_before_after_evidence`, `notify_roles` | `VerificationAgentOutput` | Hard `HumanApprovalGate`: can never set `closed_verified` autonomously |
| **ReportingService** | Generates auditable PDFs (`inspection`, `corrective_action`, `verification`, `site_summary`, `audit`) from DB state | *(Backend ReportLab service)* | Valid `%PDF-` binary stream | Records `pdf_report_generated` event in `audit_events` |

#### Orchestration Reliability Guarantees
- **Permission-Checked Tool Allowlists:** Any agent attempting to invoke a tool outside its `allowed_agents` set raises `ToolPermissionError` and logs a `denied_unauthorized` row in `agent_tool_invocations`.
- **Pydantic I/O Validation:** Every tool input and output is validated against strict Pydantic schemas (`backend/app/agents/schemas.py`).
- **Idempotency & Retries:** Duplicate workflow submissions reuse existing `completed` or `awaiting_human_approval` executions via `idempotency_key`; transient failures retry up to `max_retries` within `timeout_seconds`, and failed executions can be recovered via `POST /api/v1/agents/executions/{id}/retry` without duplicating hazards or actions.
- **Full Observability:** [AgentActivityPage.tsx](frontend/src/pages/AgentActivityPage.tsx) and `GET /api/v1/agents/metrics` display execution IDs, parent execution IDs, durations (`duration_ms`), retry counts, tool call timings, and expandable Input/Output JSON payloads.

---

## Role-Based Access Control (RBAC)

| Role | Permitted Capabilities | Enforced Restrictions |
|---|---|---|
| **Administrator** | Full user/role management, safety rule configuration, site & operational oversight | Audited on every change |
| **Safety Manager** | Create/edit sites & rules, confirm hazards, approve/assign actions, approve/reject final closures, export audit PDFs | Cannot elevate user roles |
| **Reviewer** | Review AI/inspector potential concerns (`confirmed`, `rejected`, `needs_clarification`), inspect verification records | Cannot approve final closures or manage RBAC |
| **Site Inspector** | Create/edit/submit inspections, upload photos & PDF/DOCX attachments, log observations | Cannot assign/close actions or modify safety rules |
| **Supervisor** | View assigned actions, log remediation progress, upload corrective proof photos | Cannot self-approve action closures or confirm own findings |

---

## Complete Platform Modules

- **Executive Dashboard:** Live DB-backed KPIs, 7 Recharts analytics charts, overdue monitoring, agent feed, synthetic-demo provenance banner, and **7 Societal Impact Operational Indicators**.
- **Construction Sites & Details:** Site CRUD, construction zones (required PPE & risk profile), contractors, and site-level hazard/action summaries.
- **Inspections & Creation:** Draft/submit lifecycle, 9 configurable safety categories, PyMuPDF/python-docx document text extraction, and 3-step **Worker-Friendly Reporting Mode**.
- **Evidence Center:** Secure upload (`JPG`, `JPEG`, `PNG`, `WEBP`, `PDF`), magic-byte & size checks, SHA-256 provenance, immutable originals, and separate annotated previews.
- **Hazards & Deterministic Risk Assessments:** 3-stage classification (*Detected Object* vs. *Potential Concern* vs. *Confirmed Finding*), uncertainty disclosures, human review controls, and deterministic Python risk scoring (`Likelihood × Consequence × Exposure × Controls`).
- **Corrective Actions & Verification Center:** Proposal → Supervisor Assignment → Progress Tracking → Overdue Follow-Up Sweep → Side-by-Side Before/After Evidence Comparison → Safety Officer Closure Gate.
- **AI Agent Activity & Reports:** Parent-child execution trace, durations, expandable input/output JSON payloads, failed execution retry, immutable audit trail, and 5 ReportLab PDF report exports (`Inspection`, `Corrective Action`, `Verification`, `Site Safety Summary`, `Complete Audit`).

---

## Verified Test & Evaluation Results

All figures below were measured directly in the workspace (zero fabricated metrics):

- **Backend Pytest Suite (`backend/tests/`):** **11 / 11 passed**
  - [test_acceptance_20.py](backend/tests/test_acceptance_20.py) — All 20 required end-to-end acceptance checks (`TEST 1`–`TEST 20`).
  - [test_vision_and_verification.py](backend/tests/test_vision_and_verification.py) — Quality thresholds, COCO manifest rejection, separate annotated previews, scaffolding/electrical hazard-specific verification.
  - [test_agents_and_resilience.py](backend/tests/test_agents_and_resilience.py) — PDF/DOCX extraction, submission idempotency, repeat hazards, overdue sweep, failed execution retry.
  - [test_siteguard_backend.py](backend/tests/test_siteguard_backend.py) — Deterministic risk math, path-traversal/spoofed-upload blocking, `ToolRegistry` permission enforcement, full lifecycle.
- **Frontend Build & Component Tests (`frontend/`):**
  - `tsc -b && vite build` passed cleanly (split chunks under 500 kB).
  - `vitest run`: **4 / 4 passed** (`LoginPage`, `InspectionCreatePage` Worker Mode & validation, `VerificationCenterPage`, `ReportsPage`).
- **Reproducible Evaluation Benchmark ([evaluation/run_evaluation.py](evaluation/run_evaluation.py) → [EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md)):**
  - OpenCV Multi-Condition Quality Gate (`n=9` synthetic conditions): Precision `1.0`, Recall `1.0`, F1 `1.0`.
  - Local CPU ONNX PPE Inference (`construction-ppe-safety-yolov8n-onnx` via `onnxruntime` CPU): `weights_installed: true`, mean latency `134.95 ms/image` across `n=9` samples (photorealistic field Precision/Recall/F1 is not claimed from synthetic drawings).
  - Deterministic Risk Engine: `10 / 10` (`100%`).
  - Hazard-Specific Verification Decision Engine: `8 / 8` (`100%` across `VERIFIED`, `REJECTED`, `INCONCLUSIVE`).
  - Agent Tool Governance: `21` persisted executions in seeded DB, `0` failed, unauthorized tool call blocked (`true`).

---

## Quick Start (Local Setup)

### Prerequisites
- Python `3.11+` (verified on Python `3.13.14`)
- Node.js `20+` & npm (verified on Node `26.5.0`)

### 1. Backend Setup & Demo Seed
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env

# Seed the Dubai Tower Construction Project demonstration dataset (synthetic data)
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe scripts\seed_demo.py
```

Start the FastAPI backend (`http://127.0.0.1:8000`, OpenAPI docs at `http://127.0.0.1:8000/docs`):
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Open **`http://localhost:5173`** in your browser.

### 3. Production Docker & GitHub Actions CI

Deploy locally or on any server with Docker Compose:
```powershell
$env:SITEGUARD_SECRET_KEY="replace-with-random-32plus-char-secret"
$env:SITEGUARD_ADMIN_EMAIL="admin@yourcompany.com"
$env:SITEGUARD_ADMIN_PASSWORD="StrongPassword123!"
docker compose up --build -d
```
The Nginx frontend (`http://localhost:8080`) proxies `/api/` to the FastAPI backend (`uvicorn` with 2 workers), persists data in the `siteguard_storage` volume, disables demo quick-login buttons in `production` mode, and refuses weak default secret keys.

GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) automatically runs Pytest, `evaluation/run_evaluation.py`, TypeScript/Vite production build, and Vitest on every push or pull request to `main`.

### Demo Accounts (Development Mode Only — Password: `SiteGuard123!`)
| Role | Email | Primary Demo Step |
|---|---|---|
| **Site Inspector** | `inspector@siteguard.ai` | Create inspections, Worker-Friendly intake, upload evidence |
| **Reviewer** | `reviewer@siteguard.ai` | Confirm / reject / request clarification on potential findings |
| **Safety Manager** | `manager@siteguard.ai` | Assign supervisors, review verification, approve final closure, export PDFs |
| **Supervisor** | `supervisor@siteguard.ai` | Update progress, upload corrective proof evidence |
| **Administrator** | `admin@siteguard.ai` | Manage users, RBAC roles, and safety rule matrices |

---

## Running Tests & Evaluation

```powershell
# Backend & Multi-Agent Acceptance Tests
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\ -v

# Frontend TypeScript Build & Vitest Tests
npm --prefix frontend run build
npm --prefix frontend test

# Reproducible Evaluation Suite (updates evaluation/latest_results.json & docs/EVALUATION_REPORT.md)
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

---

## Repository Structure

```text
SiteGaurd AI/
├── backend/
│   ├── app/
│   │   ├── agents/          # Structured Pydantic agent I/O contracts
│   │   ├── api/v1/          # FastAPI routers (auth, sites, inspections, evidence, hazards, actions, governance)
│   │   ├── core/            # Settings, JWT/bcrypt security, RBAC guards
│   │   ├── database/        # SQLAlchemy 2.0 engine & session management
│   │   ├── models/          # 21 relational tables
│   │   ├── orchestration/   # CoordinatorAgent, AgentOrchestrator, ToolRegistry
│   │   ├── reporting/       # ReportLab 5-type PDF generator
│   │   ├── risk/            # Deterministic Python risk matrix engine
│   │   ├── verification/    # Hazard-specific before/after verification engine
│   │   └── vision/          # Modular VisionPipeline + OpenCV quality + ONNX PPE adapter
│   └── tests/               # 11 pytest suites incl. 20 acceptance checks
├── frontend/                # React + TypeScript + Vite + Tailwind + Recharts + EN/AR RTL
├── scripts/                 # Synthetic Dubai Tower demo seed & image generator
├── evaluation/              # Reproducible benchmark suite & latest JSON results
├── models/                  # Instructions & manifest schema for optional ONNX PPE weights
├── storage/                 # Local immutable evidence, annotated previews, PDF reports, SQLite DB
└── docs/                    # Audit, CV research, evaluation, presentation, 3-min demo, Q&A, readiness
```

---

## Competition & Engineering Documentation

- [Final Technical Audit](docs/FINAL_TECHNICAL_AUDIT.md) & [Competition Upgrade Plan](docs/COMPETITION_UPGRADE_PLAN.md)
- [Technical Innovation Report](docs/TECHNICAL_INNOVATION.md)
- [Computer Vision Model & Licensing Research](docs/COMPUTER_VISION_MODEL_RESEARCH.md)
- [Evaluation Report](docs/EVALUATION_REPORT.md) & [Societal Impact Framework](docs/SOCIETAL_IMPACT.md)
- [Competition Presentation Outline](docs/COMPETITION_PRESENTATION.md) & [Three-Minute Live Demo](docs/THREE_MINUTE_DEMO.md)
- [Judging Questions & Answers](docs/JUDGING_QA.md) & [Final Competition Readiness Report](docs/FINAL_COMPETITION_READINESS_REPORT.md)
- [Architecture](ARCHITECTURE.md), [Product Requirements](PRODUCT_REQUIREMENTS.md), [Database Schema](DATABASE_SCHEMA.md), [API Specification](API_SPECIFICATION.md), [Testing Strategy](TESTING_STRATEGY.md)
