# SiteGuard AI — Testing & Evaluation Strategy

## 1. Test Pyramid

| Layer | Tools | Scope |
|---|---|---|
| **Backend Unit & API Integration** | `pytest`, `httpx` / FastAPI `TestClient`, isolated SQLite test DBs | Auth, RBAC, CRUD, upload security, path traversal blocking, deterministic risk math, state machine guards, PDF generation |
| **Multi-Agent & Tool Governance** | `pytest` | Coordinator transitions, ToolRegistry allowlist enforcement, Pydantic output validation, idempotency, retry & failure recovery |
| **Computer Vision & Verification** | `pytest` + `evaluation/` scripts | Image quality telemetry, honest fallback when weights absent, optional ONNX adapter behavior, duplicate/changed/unrelated image verification |
| **Frontend Component & UI** | `vitest`, `@testing-library/react` | Dashboard rendering, inspection form validation, hazard review controls, verification comparison UI |
| **End-to-End Workflow** | `playwright` (live FastAPI + Vite) | Full 11-step workflow: Login → Site → Inspection → Evidence → AI Analysis → Human Review → Action Proposal & Assignment → Corrective Evidence → Verification → Human Closure → PDF Download |

---

## 2. Critical Safety & Security Assertions

1. **No Fake AI / No Fabricated Confidence:** When no PPE weights are loaded, `model_confidence` must be `None` and `uncertainty_json` must disclose why.
2. **Human Gate Enforcement:** Actions cannot move from `assigned` / `in_progress` directly to `closed_verified` without corrective evidence, verification execution, and an authorized `Safety Manager` or `Administrator` approval.
3. **RBAC Enforcement:** `Supervisor` and `Site Inspector` receive `403 Forbidden` on closure approval and role management endpoints.
4. **Upload Security:** Executable spoofing (`.exe` renamed `.jpg`), oversized uploads, and `../` path traversal payloads must be rejected (`400`/`403`/`422`).
5. **Reproducible Evaluation:** `evaluation/run_evaluation.py` executes real benchmarks on the synthetic test image suite and writes honest measured metrics (never hardcoded or extrapolated) to `docs/EVALUATION_REPORT.md`.
