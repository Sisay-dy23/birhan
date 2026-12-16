# 8. Implementation Roadmap & Scaling Strategy

## 8.1 Phase plan

### Phase 0 — Prototype hardening (weeks 0–6)
- Security review: rate limiting, password reset/email verification, optional MFA for staff; secret management; HTTPS deployment.
- Alembic migrations; PostgreSQL provisioning; encrypted backup; move evidence to private object storage.
- Data retention and export/erasure workflow; DPIA draft with DBE legal/compliance.
- Pilot SOPs, consent forms (English/Amharic), officer and agent training materials.
- **Exit gate:** penetration-test findings resolved; DPIA draft accepted; demo environment stable.

### Phase 1 — Pilot (months 1–6)
- Scope: 2–4 regions, one DBE window, 300–500 SMEs, 3–5 credit officers, 3–4 monitoring officers, assisted-registration agents.
- Onboard a limited product catalogue with approved terms; import existing products.
- Run baseline time study; collect historical (de-identified, lawful) portfolio sample for model validation.
- Weekly monitoring of usage, evidence quality, alerts, officer feedback; monthly fairness and error review.
- **Exit gate:** workflow validated; ≥60% of active projects reporting; officer time reduction demonstrated; no critical security/issues; fairness review complete.

### Phase 2 — Validation & integration (months 6–12)
- Re-fit and calibrate credit and delay models on real de-identified data; out-of-time validation; model risk sign-off.
- Consented data connectors: bank statements, mobile-money records (starting with manual upload, then API), Fayda verification reference, credit bureau checks.
- SSO and product sync with DBE systems; project risk refresh scheduled in background jobs.
- Expand to 1,000–2,000 SMEs; add languages based on pilot demand.
- **Exit gate:** validated model performance acceptable to DBE risk; independent evaluation; sustainable operating budget.

### Phase 3 — Multi-institution scale (year 2)
- Partner banks/MFIs and guarantee programmes; permissioned sharing of assessments and monitoring.
- Portfolio supervision dashboard for development stakeholders; integration of repayment data from institutions.
- Service-level agreements, support team, training academy for officers/agents.
- **Exit gate:** two or more partner institutions live; recurring funding covers operations; audit and data-protection reviews passed.

### Phase 4 — National infrastructure (year 3+)
- Standardised APIs for evidence exchange with authorised institutions and payment providers.
- Regional coverage across all major regions; multi-language support; low-connectivity offline sync for field agents.
- Open, aggregated impact reporting with privacy safeguards.
- **Exit gate:** national coverage targets, interoperability standards and governance agreed with regulators.

## 8.2 Workstreams and owners (pilot)

| Workstream | Lead | Key activities |
|---|---|---|
| Product & engineering | Birhan team + DBE IT | Deployment, integrations, bug fixes, security, localisation |
| Credit policy | DBE credit head | Product criteria, threshold policy, override rules, validation sign-off |
| Monitoring operations | DBE monitoring unit | SOPs, officer training, evidence verification standards, alert response SLAs |
| Data protection & legal | DBE compliance + counsel | DPIA, consent, data-sharing agreements, retention, breach response |
| Pilot management & evaluation | Programme office + independent evaluator | Baseline, KPIs, qualitative research, quarterly reports |
| Inclusion & field operations | Partner agents | Assisted registration, SME training, feedback channels |

## 8.3 Technology roadmap items

- Background job queue for risk refresh, alerts, retention, notification (SMS/in-app).
- Notifications: in-app already; SMS/email for milestone reminders and info requests (provider chosen later with DBE procurement).
- Caching and pagination; compressed frontend; service worker for low-bandwidth preview.
- Model registry with versioning, drift dashboards and approval workflow.
- Audit log tamper-evidence (hash chaining) and export.
- Accessibility audit (WCAG basics), full Amharic and additional language translations.

## 8.4 Budget principles (illustrative categories, to be costed with DBE)

- **People:** product/engineering small team, implementation/training, data protection, independent evaluation.
- **Infrastructure:** modest cloud/on-premise servers, PostgreSQL, backup and object storage, SMS credits.
- **Governance:** DPIA/legal review, security testing, model validation.
- **Pilot support:** agent stipends, training materials, travel for monitoring.

Use grant/philanthropic funding for the pilot and institutional licence/fee revenue for sustainability. Avoid dependence on per-transaction fees on tiny loans that could crowd out the underserved.

## 8.5 Key decisions needed from DBE

1. Which products and eligibility criteria enter the pilot catalogue?
2. Who owns credit decisions and override authority under the new workflow?
3. What evidence standards satisfy credit policy (declared vs bank-verified vs mobile-money)?
4. Which integration endpoints/identity provider will be available, and when?
5. What data-retention period and data-sharing agreements will govern the pilot?
6. Who will be the pilot's independent evaluator?
