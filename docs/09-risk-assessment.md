# 9. Risk Assessment & Mitigations

Scoring: Likelihood (L) and Impact (I) rated Low / Medium / High for a pilot and national scale. Owner indicates the party accountable.

| # | Risk | L | I | Mitigation | Owner |
|---|---|---|---|---|---|
| 1 | **Model performs poorly on real borrowers** (synthetic metrics misleading) | High | High | Never use synthetic metrics for credit decisions; lawfully obtain historical portfolio; re-fit, calibrate, out-of-time validate; start as decision support with 100% human review; monitor performance and override rates | Data science + DBE risk |
| 2 | **Bias / unfair exclusion** (women, informal, rural, youth) | Medium | High | Exclude protected attributes from features; fairness audit by subgroup; track approval/override/outcome disparities; appeal and human review; clear data-quality confidence; no auto-decline | Credit policy + data protection |
| 3 | **Data protection breach / non-compliance with PDPL 1321/2024** | Medium | High | Consent with scope and timestamp; minimise data; RBAC and ownership checks; encryption in transit/at rest; audit logging; DPIA; retention/deletion automation; incident response; data-sharing agreements | DBE compliance + engineering |
| 4 | **Unauthorised access or insider misuse** | Medium | High | Short-lived JWTs; bcrypt; least-privilege roles; disable accounts immediately; audit trail; admin actions logged; evidence downloads audited; independent security test; production rate limiting and MFA for staff | Engineering + DBE IT |
| 5 | **Document/evidence fraud** (fake receipts, duplicate photos, borrowed sites) | High | Medium | SHA-256 duplicate detection; GPS and capture-date checks; officer verification; field inspection sampling; immutable audit; expense rules; potential future third-party verification | Monitoring unit |
| 6 | **Low adoption by officers or borrowers** | Medium | High | Co-design with officers; minimal forms; assisted registration; mobile-first low-bandwidth UI; local language; training; integrate into existing workflow; measure and remove friction | Programme office |
| 7 | **Sparse or poor-quality monitoring data** | High | Medium | Short monthly reporting; clear evidence requirements; reminders; assisted channels; flag missing reports as risk not as default; incentives aligned with programme | Monitoring unit |
| 8 | **Integration/connectivity failures** (no APIs, intermittent internet) | Medium | Medium | Standalone pilot with manual/CSV import; offline/low-bandwidth UI; idempotent APIs; queue/retry for future connectors; on-premise deployment option | Engineering + DBE IT |
| 9 | **Scope creep / unusable complexity** | Medium | Medium | Pilot limited to core workflow; success gates; defer optional features; user testing each release | Product lead |
| 10 | **Fraud or gaming by applicants** (inflated revenue, synthetic digital records) | Medium | Medium | Prefer verified sources with higher confidence; detect inconsistencies (digital share vs records); verification step; audit; sample checks; model monitored for anomalies | Credit + data science |
| 11 | **Legal/regulatory uncertainty** (lending rules, data localisation, cross-border) | Medium | Medium | Engage DBE legal and regulator early; keep data in-country; conservative design; formal product terms from authorised provider; no live integration claims | Legal/compliance |
| 12 | **Funding sustainability after pilot** | Medium | Medium | Mixed model (licence, programme funding, partner fees); cost discipline; demonstrate value via pilot evaluation; avoid per-tiny-loan pricing | Programme sponsor |
| 13 | **Over-reliance on the model / automation bias** | Medium | High | Decision-support framing; mandatory review note; override visible; model-card disclaimers; training on limitations; no automatic adverse action | DBE risk + product |
| 14 | **Availability/data loss** | Low | High | Managed PostgreSQL, automated encrypted backups, restore tests, health checks, monitoring, deployment redundancy | Engineering |
| 15 | **Reputational harm from a false accusation** (anomaly flags) | Medium | Medium | Flags are "for review", never public accusations; confidential case handling; officer review with notes; dismissal reasons recorded | Monitoring + communications |

## 9.1 Top three risks to manage first

1. **Real-data model validity** — schedule historical data agreement and validation before any production credit use.
2. **Data protection compliance** — complete DPIA and retention/erasure processes before onboarding real SMEs.
3. **Adoption and evidence quality** — co-design and pilot in a limited scope; success depends more on workflow fit than on model sophistication.

## 9.2 Abort / pivot criteria for the pilot

- If after 3 months fewer than 25% of active projects submit usable monthly evidence despite support, rethink the monitoring workflow (e.g., officer-assisted capture, simpler evidence).
- If officers bypass the system or override in patterns indicating mistrust, pause and co-design before scaling.
- If real-data validation shows discrimination below an agreed floor or unacceptable subgroup disparities, do not use the model for decisions; retain only transparent rule-based affordability and manual review while re-building.
