# SiteGuard AI — Product Requirements Document (PRD)

## 1. Product Vision & Societal Purpose

- **Product Name:** SiteGuard AI
- **Tagline:** *From Hazard Detection to Verified Prevention*
- **Target Category:** Dubai AI Agent Competition — **Best Societal AI Agent**
- **Problem Statement:** Construction sites frequently suffer from fragmented safety inspections where hazards are noted on paper or chat apps, lack accountable owners or deadlines, and are closed without verifiable proof of remediation.
- **Societal Value:** Protects construction workers—especially frontline laborers working at height, near heavy equipment, or in high-risk PPE zones—by ensuring every reported or detected hazard leads to an owned, deadline-tracked, evidence-verified corrective action, explained in clear, multilingual (`EN`/`AR`) language without punitive surveillance or facial recognition.
- **Decision-Support Boundary:** SiteGuard AI is strictly a human-supervised decision-support system. It never claims to guarantee site safety autonomously and mandates human approval for confirming hazards and closing corrective actions.

---

## 2. User Personas & Role Permissions

| Role | Core Responsibilities | Restricted From |
|---|---|---|
| **Administrator** | User/role management, system settings, safety rule configuration, full operational access | — |
| **Safety Manager** | Confirm findings, approve action assignments, approve/reject final closures, generate audit reports, manage sites/rules | User role elevation (Admin only) |
| **Site Inspector** | Create/edit/submit inspections, upload evidence, record manual observations, trigger hazard analysis | Approving final action closure, modifying system roles |
| **Reviewer** | Review AI/inspector potential findings (`confirmed`, `rejected`, `needs_clarification`), review verification results | Deleting sites, modifying RBAC |
| **Supervisor** | View assigned corrective actions, update progress, upload corrective evidence, respond to follow-ups | Approving own action closure, confirming own findings |

---

## 3. Functional Requirements by Module

1. **Executive Dashboard:** Database-backed KPIs (total sites, inspections, potential/confirmed hazards, high-priority unresolved, open/overdue/awaiting-verification/verified-closed actions, repeat hazard frequency, median action & closure time), 7 interactive charts, overdue monitoring, recent safety events, agent activity feed, and explicit synthetic-demo banner when demo records are active.
2. **Construction Site Management:** Create/edit sites, add zones, register supervisors & contractors, configure site-specific safety rules/matrices, and inspect site-level KPIs, hazards, and actions.
3. **Inspection Management:** Draft/submit inspections with configurable inspection types (PPE compliance, Working at height, Scaffolding, Electrical safety, Fire safety, Housekeeping, Equipment safety, Manual handling, General site inspection), site/zone selection, inspector metadata, observations, photo & PDF/DOCX uploads, and simplified worker-friendly reporting view.
4. **Evidence Management Center:** Secure upload (`JPG`, `JPEG`, `PNG`, `WEBP`, `PDF`), file-type & size checks, UUID identifiers, SHA-256 provenance, immutable originals, quality telemetry, preview modal, and RBAC-gated download.
5. **AI Hazard Intelligence:** Modular CV pipeline + manual observation fallback; strict 3-tier classification (*Detected Object* vs. *Potential Safety Concern* vs. *Confirmed Safety Finding*); bounding boxes & model confidence only when actually produced by a real loaded model; explicit uncertainty reasons (lighting, occlusion, blur, missing weights).
6. **Risk Assessment Engine:** Deterministic Python scoring (`Likelihood × Consequence × Exposure` with control mitigation), configurable per-site matrix, transparent factor breakdown, and explicit disclaimer that default matrices are demonstration configurations.
7. **Multi-Agent Orchestration:** Coordinator + 5 specialized agents + Reporting Service; persistent execution & tool logs; idempotency, retries, timeouts, and recoverable failures; dedicated AI Agent Activity inspector UI.
8. **Closed-Loop Corrective Actions & Verification:** Full 11-step workflow (`draft` → `submitted` → `potential_concern` → `confirmed` → `proposed` → `assigned` → `in_progress` → `awaiting_verification` → `VERIFIED/REJECTED/INCONCLUSIVE` → `closed_verified`); side-by-side before/after evidence comparison; overdue & repeat-hazard detection; in-app notifications.
9. **PDF Reporting & Audit Trail:** ReportLab PDF exports for Inspection, Corrective Action, Verification, Site Safety Summary, and Complete Audit Reports; immutable `audit_events` log for all critical operations.
10. **Accessibility & Multilingual Support:** English (`EN`) and Arabic (`AR` with RTL layout) interface switching, mobile-responsive layout, plain-language hazard explanations.
