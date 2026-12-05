# SiteGuard AI — Final Technical Audit (Phase Zero)

**Audit Date:** 2026-12-05  
**Repository:** `https://github.com/jaswanthk993/SiteGaurd-Ai` (Branch: `main`, Commit: `40375b1`)  
**Workspace Status:** Clean working tree, up to date with `origin/main`.  
**Baseline Test Run:** `pytest backend/tests/ -v` executed prior to any edits → **6 / 6 passed** (`15.30s`).

---

## 1. Verified Existing Capabilities

| Area | Verified Status | Evidence in Codebase |
|---|---|---|
| **Authentication & RBAC** | Working | `backend/app/core/security.py`, `backend/app/core/deps.py`, `backend/app/api/v1/auth.py` — `bcrypt` + HS256 JWT + 5 roles (`Administrator`, `Safety Manager`, `Site Inspector`, `Reviewer`, `Supervisor`) enforced via `require_permission`. |
| **Database & ORM** | Working | 21 SQLAlchemy tables in `backend/app/models/` with UUID PKs, FKs, indexes, SQLite `PRAGMA foreign_keys=ON`, and PostgreSQL-ready URL configuration. |
| **Site, Zone, Contractor, Rules CRUD** | Working | `backend/app/api/v1/sites.py` — Full CRUD and site detail overview. |
| **Inspections & Document Parsing** | Working | `backend/app/api/v1/inspections.py`, `backend/app/vision/pipeline.py` — Draft/submit lifecycle + PyMuPDF/python-docx text extraction. |
| **Evidence Storage & Provenance** | Working | `backend/app/api/v1/evidence.py` — Magic-byte + extension + size validation, SHA-256 hashing, UUID filenames, path-traversal protection (`safe_resolve_storage_file`). |
| **Deterministic Risk Engine** | Working | `backend/app/risk/engine.py` — Reproducible Python calculation (`Likelihood × Consequence × Exposure × Controls`) with configurable thresholds and demonstration matrix disclaimer. |
| **Multi-Agent Orchestration** | Working | `backend/app/orchestration/engine.py`, `tools.py`, `registry.py` — Persistent `AgentExecution` and `AgentToolInvocation` logging, allowlisted `ToolRegistry`, idempotency keys, retries, and timeouts. |
| **PDF Reporting** | Working | `backend/app/reporting/pdf_service.py` — Generates 5 ReportLab PDF report types (`inspection`, `corrective_action`, `verification`, `site_summary`, `audit`). |
| **Frontend Enterprise UI** | Working | `frontend/src/pages/` — 16 React/TypeScript pages integrated with FastAPI REST endpoints and Recharts analytics. |

---

## 2. Prioritized Audit Findings

### CRITICAL
- **C1 — PPE Object-Detection Weights Absent (`backend/app/vision/pipeline.py`):** No verified PPE ONNX weights are installed in `models/`. The pipeline currently falls back to OpenCV image quality telemetry + inspector observation text. Furthermore, `_run_onnx_inference` only returns the top single bounding box (`best_idx`) rather than all valid detections, and does not generate separate annotated preview images (`storage/previews/`).
- **C2 — Generic Verification Logic Across Distinct Hazard Types (`backend/app/verification/comparator.py`):** `compare_evidence` uses one visual comparison heuristic for all hazards rather than hazard-specific verification rules (e.g., PPE visibility vs. blocked exit clearance vs. electrical repair/isolation records vs. scaffolding competent-person sign-off). It also lacks explicit `hazard_specific_requirements`, `uncertainty`, and `additional_evidence_requests` fields in its contract.

### HIGH
- **H1 — Verification Closure Gate Allows `INCONCLUSIVE` Without Explicit Override (`backend/app/api/v1/actions.py`):** `close_action_human_gate` blocks `REJECTED` verifications from `closure_approved`, but does not enforce stricter handling when `latest_ver.outcome == "INCONCLUSIVE"` (allowing accidental closure when evidence was rated insufficient).
- **H2 — Missing State Transition Guards on Action Progress & Hazard Re-review (`backend/app/api/v1/actions.py`, `hazards.py`):** A supervisor can call `PATCH /actions/{id}/status` (`in_progress`) even when an action is still in `proposed` (unapproved/unassigned) state.
- **H3 — Missing Societal Impact Indicators in Analytics (`backend/app/api/v1/governance.py`):** `/dashboard/analytics` tracks overdue actions, repeat hazards, and median times, but omits **hazard-to-owner assignment rate (%)**, **percentage of confirmed hazards with deadlines (%)**, and **verified closure rate (%)**.
- **H4 — Small Synthetic Evaluation Scope (`evaluation/run_evaluation.py`):** Current evaluation covers 6 synthetic quality images, 8 risk cases, and 5 verification pairs. It lacks multi-condition scenarios (low lighting, occlusion, distant/multiple workers, camera angles, hazard-specific verification) and ground-truth detection test cases.

### MEDIUM
- **M1 — Agent Observability UI Missing Duration & Expandable I/O Payloads (`frontend/src/pages/AgentActivityPage.tsx`):** Execution ID, parent execution ID, start/end timestamps, execution duration (ms), and structured input/output payloads are stored in DB/API but not surfaced cleanly in the UI.
- **M2 — Worker-Friendly Mode & Arabic (`AR`) Translation Coverage (`frontend/src/pages/InspectionCreatePage.tsx`, `I18nContext.tsx`):** Worker-friendly mode currently only changes helper text rather than offering a streamlined 3-step frontline reporting flow; Arabic translations cover navigation/banners (~18 keys) rather than core page headings, forms, KPIs, and validation messages.
- **M3 — Missing Dedicated Inspection Detail Page (`frontend/src/App.tsx`):** `GET /api/v1/inspections/{id}` exists in the backend, but `/inspections` links to `/hazards` instead of a dedicated inspection detail view.
- **M4 — Follow-Up Sweep Duplicate Alert Spam & Assignment Role Check (`backend/app/api/v1/actions.py`):** Repeated calls to `/actions/follow-up-sweep` insert duplicate `overdue_alert` rows without cooldown deduplication, and `assign_action` does not check that the assignee holds an operational role (`Supervisor` or `Safety Manager`).
- **M5 — Production Secret Key Guard (`backend/app/core/config.py`):** Default `secret_key` does not raise an error if `SITEGUARD_ENV=production` is set without overriding `SITEGUARD_SECRET_KEY`.

### LOW
- **L1 — No Playwright Live Browser E2E Suite:** End-to-end tests currently run via FastAPI `TestClient` and Vitest (`jsdom`), while Playwright browser automation is not configured.
- **L2 — Chunk Size Warning in Vite Production Build:** Single JS bundle (`861 kB`) emits a Vite >500 kB chunk warning; code-splitting can improve initial load performance.

---

## 3. Competition Readiness Assessment

- **Current Baseline:** Strong, honest architectural foundation with real multi-agent orchestration, deterministic risk scoring, RBAC, and PDF reporting.
- **Key Upgrades Needed to Win *Best Societal AI Agent*:**
  1. Modularize `VisionPipeline` (`ImageQualityAnalyzer`, `PPEObjectDetector`, `HazardObservationProcessor`, `UncertaintyEvaluator`, `EvidenceProvenanceService`), add multi-detection + annotated preview rendering, and complete verified CV model/license research (`docs/COMPUTER_VISION_MODEL_RESEARCH.md`).
  2. Upgrade `VerificationAgent` to hazard-specific verification (`EvidenceQualityEvaluator`, `DuplicateEvidenceDetector`, `SceneConsistencyEvaluator`, `HazardSpecificEvidenceValidator`, `VerificationDecisionEngine`, `HumanApprovalGate`).
  3. Tighten state-transition & security guards, add societal impact KPIs, upgrade `AgentActivityPage`, Inspection detail view, streamlined Worker-Friendly Reporting Mode, and full `EN`/`AR` RTL coverage.
  4. Expand automated tests to all 20 acceptance tests + multi-condition evaluation suite + complete presentation package.

