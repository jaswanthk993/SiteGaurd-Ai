# SiteGuard AI — Competition Presentation Deck Outline (Dubai AI Agent Competition 2026)

**Award Track:** Best Societal AI Agent  
**Tagline:** *From Hazard Detection to Verified Prevention*

### Slide 1 — The Construction Safety Gap
- Frontline construction workers face preventable fall, PPE, scaffolding, and electrical hazards daily.
- Fragmented inspections fail not at *seeing* hazards, but at **ownership, deadline follow-up, and verified remediation**.

### Slide 2 — Introducing SiteGuard AI
- An autonomous, human-supervised multi-agent safety operations platform that turns observations into verified prevention.
- Built local-first, zero mandatory paid APIs, bilingual **English & RTL Arabic**.

### Slide 3 — End-to-End Architecture
- React/TypeScript (17 routes / 16 operational modules) ↔ FastAPI + RBAC (5 roles) ↔ 6-Agent Orchestration Engine + `ToolRegistry` ↔ SQLite/PostgreSQL-ready ORM & immutable `storage/`.

### Slide 4 — Multi-Agent Collaboration (Real Backend Tools, Not Chatbots)
- `CoordinatorAgent` routes `InspectionAgent` → `HazardIntelligenceAgent` → `RiskAssessmentAgent` → Human Review Gate → `CorrectiveActionAgent` → `VerificationAgent` → Human Closure Gate → `ReportingService`.

### Slide 5 — Honest Computer Vision & Uncertainty Disclosure
- Real OpenCV quality telemetry + optional CPU ONNX PPE detector + honest human-observation fallback when weights are absent.
- Never fabricates bounding boxes or confidence numbers; separates *potential concern* from *confirmed finding*.

### Slide 6 — Deterministic Risk & Hazard-Specific Verification
- Deterministic Python risk scoring (`Likelihood × Consequence × Exposure × Controls`) — zero LLM guesswork.
- `VerificationAgent` enforces hazard-specific evidence checks (e.g., electrical LOTO/repair attestation, scaffolding competent-person check, duplicate SHA-256 rejection) and **never auto-closes** critical findings.

### Slide 7 — Societal Impact & Worker Dignity
- **Worker-Friendly Reporting Mode** (3-step visual intake, no AI jargon, Arabic RTL).
- **Privacy by Design:** Zero facial recognition, zero continuous CCTV surveillance, zero automated worker punishment.
- **7 Live Societal Indicators:** Hazard-to-owner rate, confirmed hazards with deadlines, overdue visibility, verified closure rate, repeat hazard frequency, median action & closure times.

### Slide 8 — Verification, Evaluation & Roadmap
- Verified via 11 backend test suites (including all 20 required acceptance checks), Vitest component tests, and reproducible evaluation benchmarks (`docs/EVALUATION_REPORT.md`).
- Next step: Field pilot with UAE contractors and deployment of Apache-2.0 fine-tuned RT-DETRv2 PPE weights.
