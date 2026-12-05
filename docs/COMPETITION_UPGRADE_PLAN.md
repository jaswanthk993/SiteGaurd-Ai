# SiteGuard AI — Competition Upgrade Plan

Based on [FINAL_TECHNICAL_AUDIT.md](file:///c:/Users/siriu/Downloads/SiteGaurd%20AI/docs/FINAL_TECHNICAL_AUDIT.md), all upgrades were organized into incremental, tested phases preserving existing functionality:

1. **Phase B & H — Security & State-Transition Hardening:** Production secret guard, `proposed -> in_progress` block, assignee role validation, 6h follow-up alert deduplication, `Supervisor`/`Safety Manager` proof-submission guard, and explicit `override_inconclusive` requirement on closure.
2. **Phase C — CV Research & VisionPipeline Upgrade:** Model/license research (`COMPUTER_VISION_MODEL_RESEARCH.md`), modular `ImageQualityAnalyzer`, `PPEObjectDetector` (`onnxruntime` CPU + OpenCV DNN + multi-object NMS), `HazardObservationProcessor`, `UncertaintyEvaluator`, `EvidenceProvenanceService`, and separate annotated preview rendering.
3. **Phase D — Hazard-Specific VerificationAgent Architecture:** `EvidenceQualityEvaluator`, `DuplicateEvidenceDetector`, `SceneConsistencyEvaluator`, `HazardSpecificEvidenceValidator`, `VerificationDecisionEngine`, and `HumanApprovalGate`.
4. **Phase E — Observability & Societal Indicators:** Execution `duration_ms`, expandable I/O payloads, and all 7 DB-backed societal impact indicators in `/api/v1/dashboard/analytics`.
5. **Phase F & G — Frontend UX, Worker Mode & Arabic RTL:** Streamlined 3-step Worker-Friendly Reporting Mode, `InspectionDetailPage`, expanded `EN`/`AR` translations, hazard-specific verification checklist UI, and Vite `manualChunks` splitting.
6. **Phase I & J — Expanded Evaluation, 20 Acceptance Tests & Competition Docs:** `test_acceptance_20.py`, `test_vision_and_verification.py`, 9-condition CV quality + 8-pair verification benchmark, and full presentation/readiness documentation.
