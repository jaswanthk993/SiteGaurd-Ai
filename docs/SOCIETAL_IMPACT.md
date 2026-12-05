# SiteGuard AI — Societal Impact Framework

## Why Construction Safety Matters
Construction workers face high rates of preventable fall, struck-by, scaffolding, and electrical injuries. Across multi-contractor sites, hazards are frequently noted informally without accountable owners, deadlines, or verified closure evidence.

## Implemented Operational Indicators (Live Database Calculations)
SiteGuard AI computes 7 accountability indicators directly in `/api/v1/dashboard/analytics` and displays them on the Executive Dashboard, always labeled by scope (`synthetic_demonstration` vs. `operational_pilot`):

1. **Hazard-to-Owner Assignment Rate (%):** Share of corrective actions assigned to a named supervisor.
2. **Confirmed Hazards with Deadlines (%):** Share of confirmed findings carrying an explicit SLA deadline.
3. **Overdue Corrective-Action Visibility:** Live count of unresolved actions past SLA deadline.
4. **Verified Closure Rate (%):** Share of actions closed with non-duplicate proof + authorized Safety Manager sign-off.
5. **Repeat Hazard Frequency (%):** Share of hazards flagged as recurring within the same site & category.
6. **Median Time to Corrective Action (hours):** Measured from hazard creation to action proposal.
7. **Median Time to Verified Closure (hours):** Measured from action creation to verified officer closure.

*(Honesty Notice: Current values in the seeded environment reflect synthetic demonstration data only; no real-world injury reduction is claimed prior to field pilot deployment.)*

## Human-Centered Ethics, Worker Accessibility & Privacy
- **Worker-Friendly Reporting Mode:** 3-step visual intake (location, plain hazard tiles, photo upload) requiring zero AI terminology.
- **Multilingual (`EN` / `AR` RTL):** Full navigation, worker intake, and validation support for Arabic-speaking and English-speaking personnel.
- **Strict Privacy Safeguards:** No facial recognition, no biometric tracking, no continuous CCTV monitoring, and no automated worker disciplinary scoring.

