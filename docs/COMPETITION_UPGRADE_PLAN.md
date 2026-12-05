# SiteGuard AI — Competition Upgrade Plan

Based on [FINAL_TECHNICAL_AUDIT.md](file:///c:/Users/siriu/Downloads/SiteGaurd%20AI/docs/FINAL_TECHNICAL_AUDIT.md), upgrades will proceed incrementally in small, tested phases preserving all existing functionality.

---

## Phase B & H — Security, State-Transition & Reliability Hardening
1. Enforce `SITEGUARD_SECRET_KEY` check when `env == "production"` in `backend/app/core/config.py`.
2. Add strict state-transition guards in `backend/app/api/v1/actions.py` and `hazards.py`:
   - Block `proposed -> in_progress` before manager approval/assignment.
   - Require `VERIFIED` outcome (or explicit `override_inconclusive=True` with detailed justification) for `closure_approved`, while strictly blocking `REJECTED`.
   - Validate assignee role (`Supervisor` / `Safety Manager`) on assignment.
   - Deduplicate `overdue_alert` follow-up events within a 6-hour cooldown window.
   - Restrict `submit_corrective_evidence` to `Supervisor`, `Safety Manager`, or `Administrator`.

## Phase C — Computer Vision Research & VisionPipeline Upgrade
1. Document verified pretrained PPE detection models, dataset provenance, and licensing in `docs/COMPUTER_VISION_MODEL_RESEARCH.md`.
2. Refactor `backend/app/vision/pipeline.py` into explicit modular classes (`ImageQualityAnalyzer`, `PPEObjectDetector`, `HazardObservationProcessor`, `UncertaintyEvaluator`, `EvidenceProvenanceService`, coordinated by `VisionPipeline`).
3. Support multi-object bounding-box extraction, inference latency measurement, and separate annotated image preview generation (`storage/previews/`) without altering immutable originals; expose `/api/v1/evidence/{id}/annotated`.

## Phase D — Hazard-Specific VerificationAgent Architecture
1. Refactor `backend/app/verification/comparator.py` into `EvidenceQualityEvaluator`, `DuplicateEvidenceDetector`, `SceneConsistencyEvaluator`, `HazardSpecificEvidenceValidator`, `VerificationDecisionEngine`, and `HumanApprovalGate`.
2. Enforce category-specific verification rules (`missing_hard_hat`, `missing_safety_vest`, `housekeeping`/`blocked_exit`, `electrical_safety`, `scaffolding`, `working_at_height`).
3. Return structured reasoning, hazard-specific requirements, uncertainty, and additional evidence requests; expose them via API & UI.

## Phase E — Multi-Agent Observability & Societal Impact Metrics
1. Enrich `AgentExecution` API serialization with duration (`duration_ms`), parent/child metadata, and input/output summaries.
2. Add all 7 societal impact indicators to `/api/v1/dashboard/analytics` (strictly DB-derived, separating synthetic demo vs. operational data).

## Phase F & G — Frontend UX, Worker-Friendly Mode & Complete EN/AR RTL
1. Upgrade `AgentActivityPage.tsx` with execution timeline, parent links, durations, and expandable I/O payloads.
2. Upgrade `HazardDetailPage.tsx` & `ActionDetailPage.tsx` / `VerificationCenterPage.tsx` to display annotated previews, hazard-specific verification checklists, uncertainty, and additional evidence requests.
3. Add `InspectionDetailPage.tsx` (`/inspections/:inspectionId`).
4. Upgrade `InspectionCreatePage.tsx` with a genuinely simplified mobile-first Worker-Friendly Reporting Mode (quick hazard tiles, zone selector, photo upload, optional note, zero AI jargon).
5. Expand `I18nContext.tsx` and core pages for comprehensive English/Arabic RTL coverage and societal impact indicators on `DashboardPage.tsx`.

## Phase I & J — Expanded Evaluation, 20 Acceptance Tests & Competition Docs
1. Expand `evaluation/run_evaluation.py` with multi-condition CV quality/uncertainty scenarios, hazard-specific verification pairs, risk edge cases, and agent resilience checks.
2. Add explicit automated tests covering all **20 Required Acceptance Tests** (`backend/tests/test_acceptance_20.py`) + updated Vitest tests.
3. Deliver `docs/TECHNICAL_INNOVATION.md`, `docs/COMPETITION_PRESENTATION.md`, `docs/THREE_MINUTE_DEMO.md`, `docs/FINAL_COMPETITION_READINESS_REPORT.md`, and updated `DEMO_SCRIPT.md`, `JUDGING_QA.md`, `SOCIETAL_IMPACT.md`, `EVALUATION_REPORT.md`, and `README.md`.

