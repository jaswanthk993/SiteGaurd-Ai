# SiteGuard AI — API Specification

Base URL: `/api/v1` (Interactive OpenAPI docs at `/docs`).
All protected endpoints require `Authorization: Bearer <jwt>` unless marked public.

## 1. Authentication & Users
- `POST /api/v1/auth/login` — Authenticate email/password, returns JWT + user profile + permissions.
- `GET /api/v1/auth/me` — Current authenticated user profile.
- `PATCH /api/v1/auth/me/preferences` — Update `preferred_language` (`en`|`ar`).
- `GET /api/v1/users` — List users (Admin / Safety Manager).
- `POST /api/v1/users` — Create user with role assignment (Admin).
- `PATCH /api/v1/users/{user_id}` — Update user role or active status (Admin).
- `GET /api/v1/roles` — List roles and permissions.

## 2. Construction Sites, Zones, Contractors & Rules
- `GET /api/v1/sites` — List sites with summary counts (search, status filter).
- `POST /api/v1/sites` — Create construction site (Admin / Safety Manager).
- `GET /api/v1/sites/{site_id}` — Site detail with zones, contractors, rules, unresolved hazards, actions.
- `PATCH /api/v1/sites/{site_id}` — Update site metadata.
- `POST /api/v1/sites/{site_id}/zones` — Add construction zone.
- `POST /api/v1/sites/{site_id}/contractors` — Associate contractor.
- `GET /api/v1/rules` / `POST /api/v1/rules` / `PATCH /api/v1/rules/{rule_id}` — View and configure safety rules & risk matrix.

## 3. Inspections & Observations
- `GET /api/v1/inspections` — Paginated, filterable, searchable list of inspections.
- `POST /api/v1/inspections` — Create draft or submitted inspection.
- `GET /api/v1/inspections/{inspection_id}` — Inspection details, observations, evidence, hazards.
- `PATCH /api/v1/inspections/{inspection_id}` — Update draft inspection.
- `POST /api/v1/inspections/{inspection_id}/submit` — Submit inspection & invoke `CoordinatorAgent` inspection workflow.
- `POST /api/v1/inspections/{inspection_id}/observations` — Add manual structured observation.

## 4. Evidence Management
- `GET /api/v1/evidence` — List evidence metadata with filters (`inspection_id`, `hazard_id`, `purpose`).
- `POST /api/v1/evidence/upload` — Multipart upload (`JPG`, `JPEG`, `PNG`, `WEBP`, `PDF`), magic-byte + size validation, SHA-256 hash, OpenCV image quality telemetry, optional PyMuPDF/DOCX inspection text extraction.
- `GET /api/v1/evidence/{evidence_id}` — Evidence metadata.
- `GET /api/v1/evidence/{evidence_id}/file` — Secure file stream (RBAC-checked, never exposes local OS path).

## 5. Hazards & Risk Assessments
- `GET /api/v1/hazards` — List hazards with filtering (`site_id`, `severity`, `review_status`, `category`).
- `POST /api/v1/hazards/manual` — Record manual human hazard observation.
- `POST /api/v1/hazards/analyze-evidence` — Run `CoordinatorAgent` hazard intelligence + deterministic risk assessment on an evidence item.
- `GET /api/v1/hazards/{hazard_id}` — Full hazard detail, evidence, quality/uncertainty telemetry, risk assessment, and proposed/active actions.
- `POST /api/v1/hazards/{hazard_id}/review` — Human review decision (`confirmed`, `rejected`, `needs_clarification`) by Reviewer/Safety Manager/Admin.
- `POST /api/v1/hazards/{hazard_id}/reassess` — Recalculate deterministic risk score with updated factors/rule config.

## 6. Corrective Actions & Verification
- `GET /api/v1/actions` — List corrective actions (filter by status, priority, overdue, site, assignee).
- `POST /api/v1/actions/propose/{hazard_id}` — Invoke `CorrectiveActionAgent` to propose action for confirmed hazard.
- `GET /api/v1/actions/{action_id}` — Full action detail, assignment, follow-ups, evidence, verification records.
- `POST /api/v1/actions/{action_id}/assign` — Approve & assign action to a Supervisor (Safety Manager / Admin).
- `PATCH /api/v1/actions/{action_id}/status` — Supervisor marks `in_progress` + progress note.
- `POST /api/v1/actions/follow-up-sweep` — Run `CorrectiveActionAgent` overdue/follow-up scan.
- `POST /api/v1/actions/{action_id}/submit-evidence` — Supervisor uploads corrective proof & triggers `VerificationAgent`.
- `POST /api/v1/actions/{action_id}/close` — Safety Manager / Admin approves or rejects final closure (`closed_verified` | `closure_rejected`).

## 7. Multi-Agent Observability, Analytics, Notifications, Reports & Audit
- `GET /api/v1/agents/executions` — List agent executions with status, retries, tool invocations.
- `GET /api/v1/agents/executions/{execution_id}` — Detailed execution trace & tool invocation history.
- `POST /api/v1/agents/executions/{execution_id}/retry` — Recover/retry failed agent execution.
- `GET /api/v1/dashboard/analytics` — Live database-backed KPIs & chart series (distinguishing synthetic demo vs pilot data).
- `GET /api/v1/notifications` / `POST /api/v1/notifications/{id}/read` / `POST /api/v1/notifications/read-all`.
- `GET /api/v1/audit-events` — Filterable audit log.
- `GET /api/v1/reports/types` & `POST /api/v1/reports/generate` — Generate & stream ReportLab PDF (`inspection`, `corrective_action`, `verification`, `site_summary`, `audit`).
- `GET /api/v1/health` — System health + DB connectivity + Vision adapter status.
