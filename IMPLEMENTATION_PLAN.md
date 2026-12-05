# SiteGuard AI — Implementation Plan

## 1. Repository Inspection Summary

- **Inspection Date:** 2026-12-05
- **Initial State:** Empty workspace (`c:\Users\siriu\Downloads\SiteGaurd AI`). No existing source files, schemas, or model weights present.
- **Available Runtimes:** Python 3.13.14 (`pip 26.1.2`), Node.js v26.5.0 (`npm 11.17.0`), Git 2.56.1.
- **Existing Code / Debt:** None; greenfield build following the unified SiteGuard AI architecture.
- **Technical Risks & Mitigations:**
  - *Computer Vision Model Licensing & Availability:* Standard COCO YOLO weights only detect `person` (not hard hats or vests), and Ultralytics carries AGPL-3.0 licensing unless commercial/permissive ONNX weights are supplied. **Mitigation:** Implement a modular `VisionAdapter` interface with OpenCV/Pillow image quality analysis + `ONNXPPEDetectorAdapter` (for user-supplied Apache-2.0/MIT ONNX PPE weights placed in `models/`) + an honest `ObservationFallbackAdapter` that never fabricates detections or confidence scores.
  - *Python 3.13 Compatibility:* Legacy `passlib` fails against modern `bcrypt` 4.x and removed `crypt` module. **Mitigation:** Use `bcrypt` directly (or `hmac`/`pbkdf2`) and `PyJWT` for stateless token auth.
  - *Local-Only Execution:* No paid APIs, cloud DBs, or runtime model downloads. **Mitigation:** Local SQLite with PostgreSQL-ready SQLAlchemy models, local `storage/` filesystem with path-traversal protection, and deterministic Python risk scoring.
  - *Windows Sandbox / Server Verification:* Local Vite + FastAPI servers must bind to `localhost` cleanly and run automated Playwright/Pytest verification.

---

## 2. Phased Execution Checklist

### Phase 1 — Project Foundation
- [x] Repository inspection and initial architecture documentation (`IMPLEMENTATION_PLAN.md`, `ARCHITECTURE.md`, `PRODUCT_REQUIREMENTS.md`, `DATABASE_SCHEMA.md`, `API_SPECIFICATION.md`, `TESTING_STRATEGY.md`)
- [x] Directory structure (`backend/`, `frontend/`, `storage/`, `models/`, `scripts/`, `evaluation/`, `docs/`)
- [x] Backend Python virtual environment and `requirements.txt`
- [x] SQLAlchemy engine, session management, base models, and `.env.example`
- [x] Authentication (`PyJWT` + `bcrypt`), RBAC middleware, and initial user/role seed
- [x] Frontend Vite + React + TypeScript + Tailwind + shadcn-style UI foundation + bilingual (`EN`/`AR`) i18n context

### Phase 2 — Core Operations
- [x] Construction site, zone, contractor, and site safety rule CRUD APIs
- [x] Inspection management (draft/submit, categories, observations, PyMuPDF/python-docx document text extraction)
- [x] Evidence management center (secure upload, MIME & magic-byte validation, SHA-256 provenance, original image preservation, path-traversal-safe retrieval)
- [x] Hazard records and configurable deterministic risk assessment engine (`Likelihood × Consequence × Exposure` with control modifier)

### Phase 3 — AI Intelligence (Computer Vision & Uncertainty)
- [x] OpenCV + Pillow image quality & provenance analyzer (resolution, Laplacian blur, brightness, contrast)
- [x] Pluggable `VisionAdapter` registry (`ONNXPPEDetectorAdapter` + `ObservationFallbackAdapter`)
- [x] Explicit distinction between *Detected Object*, *Potential Safety Concern*, and *Confirmed Safety Finding*
- [x] Uncertainty communication and human review workflow (confirm, reject, request clarification)

### Phase 4 — Multi-Agent Orchestration Engine
- [x] Controlled `ToolRegistry` with per-agent permission allowlists and Pydantic I/O validation
- [x] Persistent `agent_executions` and `agent_tool_invocations` tracking with idempotency, retries, and timeouts
- [x] `CoordinatorAgent` managing transitions and recoverable workflows
- [x] `InspectionAgent`, `HazardIntelligenceAgent`, `RiskAssessmentAgent`, `CorrectiveActionAgent`, `VerificationAgent`, `ReportingService`

### Phase 5 — Closed-Loop Corrective-Action Workflow
- [x] Corrective-action proposal, human approval, and supervisor assignment
- [x] Deadline tracking, overdue sweep, repeat-hazard detection, and follow-up event log
- [x] Before/after evidence comparison engine (OpenCV structural/histogram/pHash/edge analysis + duplicate rejection)
- [x] Three-state verification outcomes (`VERIFIED`, `REJECTED`, `INCONCLUSIVE`) with mandatory human closure approval
- [x] In-application notification engine for all lifecycle events

### Phase 6 — Reporting & Executive Analytics
- [x] Real database-backed KPIs and Recharts analytics (zero hardcoded operational numbers; synthetic demo badge)
- [x] ReportLab PDF generation for all 5 report types (Inspection, Corrective Action, Verification, Site Safety Summary, Complete Audit Report)
- [x] Complete frontend integration across all 16 required pages

### Phase 7 — Evaluation & Testing
- [x] Backend Pytest suite (auth, RBAC, CRUD, uploads, risk determinism, lifecycle state machine, PDFs, security)
- [x] Agent orchestration tests (handoffs, tool permission enforcement, failure recovery, idempotency, timeouts)
- [x] Evaluation scripts (`evaluation/`) measuring CV metrics, risk consistency, agent reliability, and verification accuracy without fabrication
- [x] Frontend tests (Vitest + React Testing Library) and live FastAPI endpoint verification (Note: headless Playwright browser E2E was not installed/run in this offline sandbox; full workflow E2E was verified via FastAPI `TestClient` + live Uvicorn probe)

### Phase 8 — Competition Readiness
- [x] Synthetic Dubai Tower Construction Project demonstration dataset + programmatic test images
- [x] `README.md`, `docs/EVALUATION_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/JUDGING_QA.md`, `docs/SOCIETAL_IMPACT.md`
- [x] Full verification pass and final readiness report
