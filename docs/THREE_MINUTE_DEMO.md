# SiteGuard AI — Three-Minute Live Competition Demo

**Site:** Dubai Tower Construction Project (`SYNTHETIC DEMO`) • **Zone:** Zone B, Level 3  
**Objective:** Demonstrate the complete hazard-to-verified-closure lifecycle in 3 minutes.

---

### 0:00 – 0:30 | Hook & Worker-Friendly Reporting (`inspector@siteguard.ai`)
1. Sign in as **Site Inspector** (`inspector@siteguard.ai`).
2. Open **New Inspection** (`/inspections/new`), toggle **Simple Worker Reporting Mode** and switch briefly to **AR** (`RTL` Arabic) to show worker accessibility, then switch back to **EN**.
3. Select **Dubai Tower Construction Project** → **Zone B, Level 3**, tap **Missing Hard Hat / Vest**, upload the synthetic no-hard-hat photograph, and click **Send Safety Report**.

### 0:30 – 1:15 | Multi-Agent Analysis, Uncertainty & Human Review (`reviewer@siteguard.ai`)
4. Open the created **Hazard Detail** page: show OpenCV image quality telemetry, honest fallback / uncertainty disclosure (never fabricating confidence), and deterministic Python Risk Score.
5. Sign in as **Reviewer** (`reviewer@siteguard.ai`) and click **Confirm Finding & Propose Action** (`CorrectiveActionAgent` creates a `proposed` action with SLA deadline).

### 1:15 – 2:15 | Assignment, Rejecting Bad Evidence & Hazard-Specific Verification (`manager@siteguard.ai` & `supervisor@siteguard.ai`)
6. Sign in as **Safety Manager** (`manager@siteguard.ai`), open the action, and assign it to **Supervisor** (`Khalid Darwish`).
7. Sign in as **Supervisor** (`supervisor@siteguard.ai`), mark **In Progress**, then upload the **original hazard photo** as proof → `VerificationAgent` immediately returns **`REJECTED`** (duplicate SHA-256/scene detected).
8. Upload the **remediated hard-hat photo** with supervisor PPE confirmation notes → `VerificationAgent` returns **`VERIFIED`**, showing hazard-specific requirements satisfied while keeping status `awaiting_verification` (no AI auto-closure!).

### 2:15 – 3:00 | Mandatory Officer Closure, Agent Trace & PDF Audit (`manager@siteguard.ai`)
9. Sign in as **Safety Manager**, open **Verification Center**, and click **Approve Closure**.
10. Open **AI Agent Activity** (`/agents`) to expand `CoordinatorAgent` → child agent I/O payloads, durations, and tool invocations.
11. Open **Executive Dashboard** (`/`) showing updated **Societal Impact Operational Indicators**, then download the **Complete Audit Report (PDF)** on `/reports`.
