# SiteGuard AI — Three-Minute Competition Demo Script

**Category:** Best Societal AI Agent (Dubai AI Agent Competition)  
**Tagline:** *From Hazard Detection to Verified Prevention*

---

### 0:00 – 0:30 | The Societal Challenge
- Construction workers remain among the most vulnerable frontline workers globally. Too often, safety inspections end at a photo in a chat group—no assigned owner, no SLA deadline, and no proof the hazard was actually fixed.
- **SiteGuard AI** closes the loop: `IDENTIFY → UNDERSTAND → ASSESS → ACT → FOLLOW UP → VERIFY → REPORT`, built with English + RTL Arabic accessibility and zero punitive facial recognition.

### 0:30 – 1:15 | Live Inspection & Honest AI Hazard Intelligence
- Log in as **Site Inspector** (`inspector@siteguard.ai`) and open **New Inspection** for **Dubai Tower Construction Project — Zone B, Level 3** (clearly badged `SYNTHETIC DEMO`).
- Show **Simple Worker Reporting Mode** and upload an inspection photograph.
- Submit the inspection: `CoordinatorAgent` orchestrates `InspectionAgent` → `HazardIntelligenceAgent` → `RiskAssessmentAgent`.
- Open the **Hazard Detail** page: highlight that SiteGuard AI distinguishes *potential concern* from *confirmed finding*, reports real OpenCV image quality telemetry, and explicitly discloses uncertainty when local PPE weights are absent rather than fabricating confidence scores.

### 1:15 – 2:00 | Deterministic Risk, Human Review & Accountable Ownership
- Show the **Deterministic Risk Assessment** (`Likelihood × Consequence × Exposure × Controls`) computed in Python.
- Switch to **Reviewer** (`reviewer@siteguard.ai`) and confirm the hazard—triggering `CorrectiveActionAgent` to propose an action with an SLA deadline.
- Switch to **Safety Manager** (`manager@siteguard.ai`) and assign the action to **Supervisor** (`supervisor@siteguard.ai`).

### 2:00 – 2:40 | Verification Center & Mandatory Human Closure
- Log in as **Supervisor**, attempt to re-upload a duplicate photo -> `VerificationAgent` returns **`REJECTED`** (duplicate hash/scene detected).
- Upload a valid remediation photo -> `VerificationAgent` computes before/after structural & perceptual comparison and returns **`VERIFIED`**, yet **still refuses to auto-close** the safety-critical finding.
- Log in as **Safety Manager** to approve final closure.

### 2:40 – 3:00 | Executive Dashboard, Agent Observability & PDF Audit Report
- Open **AI Agent Activity** to inspect parent-child agent executions and permission-checked tool invocations.
- Open **Executive Dashboard** (all KPIs live from SQLite) and export a **Complete Audit Report PDF** via ReportLab.
