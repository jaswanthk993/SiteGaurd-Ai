# SiteGuard AI — Final Technical Audit (Phase Zero)

**Audit Date:** 2026-12-05  
**Repository:** `https://github.com/jaswanthk993/SiteGaurd-Ai` (Branch: `main`, Baseline Commit: `40375b1`)  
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
- **C1 — PPE Object-Detection Weights Absent (`backend/app/vision/pipeline.py`):** No verified PPE ONNX weights are installed in `models/`. The baseline pipeline only kept the top bounding box (`best_idx`) when ONNX ran and did not generate separate annotated preview images (`storage/previews/`).
- **C2 — Generic Verification Logic Across Distinct Hazard Types (`backend/app/verification/comparator.py`):** `compare_evidence` used one visual comparison rule for all hazards rather than hazard-specific verification rules (e.g., PPE visibility vs. blocked exit clearance vs. electrical repair/isolation records vs. scaffolding competent-person sign-off).

### HIGH
- **H1 — Verification Closure Gate Allowed `INCONCLUSIVE` Without Explicit Override (`backend/app/api/v1/actions.py`):** `close_action_human_gate` blocked `REJECTED` verifications from `closure_approved`, but did not require explicit Safety Officer override when `latest_ver.outcome == "INCONCLUSIVE"`.
- **H2 — Missing State Transition Guard on Action Progress (`backend/app/api/v1/actions.py`):** A supervisor could call `PATCH /actions/{id}/status` (`in_progress`) while an action was still `proposed`.
- **H3 — Missing Societal Impact Indicators in Analytics (`backend/app/api/v1/governance.py`):** `/dashboard/analytics` omitted hazard-to-owner assignment rate (%), confirmed hazards with deadlines (%), and verified closure rate (%).
- **H4 — Small Synthetic Evaluation Scope (`evaluation/run_evaluation.py`):** Lacked multi-condition scenarios (low lighting, occlusion, distant/multiple workers, camera angles, helmet colors, hazard-specific verification).

### MEDIUM
- **M1 — Agent Observability UI Missing Duration & Expandable I/O Payloads (`frontend/src/pages/AgentActivityPage.tsx`).**
- **M2 — Worker-Friendly Mode & Arabic (`AR`) Translation Coverage (`frontend/src/pages/InspectionCreatePage.tsx`, `I18nContext.tsx`).**
- **M3 — Missing Dedicated Inspection Detail Page (`frontend/src/App.tsx`).**
- **M4 — Follow-Up Sweep Duplicate Alert Spam & Assignment Role Check (`backend/app/api/v1/actions.py`).**
- **M5 — Production Secret Key Guard (`backend/app/core/config.py`).**

### LOW
- **L1 — No Playwright Live Browser E2E Suite** (addressed with Vitest + FastAPI `TestClient` + live Uvicorn probing).
- **L2 — Chunk Size Warning in Vite Production Build** (JS bundle >500 kB before code-splitting).
