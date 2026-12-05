# SiteGuard AI — Autonomous Construction Safety, Hazard Intelligence & Corrective-Action Platform

**Tagline:** *From Hazard Detection to Verified Prevention*  
**Core Workflow:** `IDENTIFY → UNDERSTAND → ASSESS → ACT → FOLLOW UP → VERIFY → REPORT`

SiteGuard AI is an integrated, local-first, human-supervised multi-agent safety operations platform built for the **Dubai AI Agent Competition (Best Societal AI Agent)**.

---

## Key Capabilities

- **Multi-Agent Orchestration (`backend/app/orchestration/`):** `CoordinatorAgent`, `InspectionAgent`, `HazardIntelligenceAgent`, `RiskAssessmentAgent`, `CorrectiveActionAgent`, `VerificationAgent`, and `ReportingService`, governed by a permission-checked `ToolRegistry`, persistent execution logs, idempotency keys, retries, and recoverable failure handling.
- **Honest Modular Computer Vision (`backend/app/vision/pipeline.py`):** Computes real OpenCV/Pillow image quality metrics (resolution, Laplacian sharpness, brightness, contrast, SHA-256) and supports optional local ONNX PPE weights (`models/ppe_detector.onnx`) without runtime downloads or fabricated confidence scores.
- **Deterministic Risk Engine (`backend/app/risk/engine.py`):** Auditable Python calculation (`Likelihood × Consequence × Exposure × Controls`) against configurable per-site safety rules.
- **Closed-Loop Verification (`backend/app/verification/comparator.py`):** OpenCV structural/histogram/perceptual-hash before/after comparison returning `VERIFIED`, `REJECTED` (e.g., duplicate or unrelated photos), or `INCONCLUSIVE` (e.g., blurry photos), with mandatory human safety-officer closure approval.
- **Enterprise React + TypeScript Frontend (`frontend/`):** 16 full pages, live database-backed Recharts analytics, ReportLab PDF export (5 report types), RBAC (5 roles), and bilingual English / Arabic (`RTL`) UI.

---

## Project Structure

- `backend/` — FastAPI, SQLAlchemy ORM (SQLite default, PostgreSQL-ready), PyJWT/bcrypt auth, ReportLab PDFs, PyMuPDF/python-docx document parsing, Pytest suite.
- `frontend/` — React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Hook Form + Zod, Recharts, Vitest + React Testing Library.
- `scripts/seed_demo.py` — Generates synthetic test images and seeds the **Dubai Tower Construction Project** demonstration scenarios (`is_synthetic_demo=True`).
- `evaluation/run_evaluation.py` — Reproducible evaluation benchmark generating `docs/EVALUATION_REPORT.md`.
- `models/` — Instructions (`models/README.md`) for placing optional Apache-2.0/MIT ONNX PPE weights.
- `storage/` — Local immutable evidence (`storage/evidence/`) and generated PDF reports (`storage/reports/`).

---

## Competition & Engineering Documentation

- [Technical Audit](docs/FINAL_TECHNICAL_AUDIT.md) & [Upgrade Plan](docs/COMPETITION_UPGRADE_PLAN.md)
- [CV Model & Licensing Research](docs/COMPUTER_VISION_MODEL_RESEARCH.md)
- [Evaluation Report](docs/EVALUATION_REPORT.md) & [Societal Impact Framework](docs/SOCIETAL_IMPACT.md)
- [Technical Innovation](docs/TECHNICAL_INNOVATION.md), [Presentation Outline](docs/COMPETITION_PRESENTATION.md), [3-Minute Demo](docs/THREE_MINUTE_DEMO.md), [Judging Q&A](docs/JUDGING_QA.md)
- [Final Competition Readiness Report](docs/FINAL_COMPETITION_READINESS_REPORT.md)

---

## Quick Start (Local Windows / Linux / macOS)

### 1. Backend Setup
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env
```

Seed the synthetic Dubai Tower demonstration dataset:
```powershell
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe scripts\seed_demo.py
```

Start the FastAPI backend (`http://127.0.0.1:8000`, Swagger UI at `/docs`):
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:5173` in your browser.

### Demo Accounts (Password: `SiteGuard123!`)
- **Safety Manager:** `manager@siteguard.ai`
- **Site Inspector:** `inspector@siteguard.ai`
- **Reviewer:** `reviewer@siteguard.ai`
- **Supervisor:** `supervisor@siteguard.ai`
- **Administrator:** `admin@siteguard.ai`

---

## Running Tests & Evaluation

```powershell
# Backend & Multi-Agent Tests
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\ -v

# Frontend Component Tests
npm --prefix frontend test

# Reproducible Evaluation Suite
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe evaluation\run_evaluation.py
```
