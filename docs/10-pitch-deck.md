# Birhan — Competition Pitch Deck (DBE KAMA Cohort 1)

*Speaker notes and slide copy. A styled HTML version is in `docs/pitch-deck.html`.*

---

## Slide 1 — Title
**Birhan (ብርሃን) — Light on every SME financing decision.**
One integrated platform for SME appraisal, financing access and project accountability in Ethiopia.
DBE KAMA Cohort 1 · Functional prototype.

## Slide 2 — The challenge DBE published
DBE’s KAMA brief (*“Appraisals on current evidence”*) reports:
- **94 / 100 loans require collateral**
- **42.8% of small firms cite collateral as a barrier**
- **91,615 collateral-registry notices** exist

The problem is not only collateral — it is **evidence**. Thin records, manual appraisal and paper-based monitoring keep viable SMEs out and hide project risk after disbursement.
*(Source: apply.kama.et DBE challenge page.)*

## Slide 3 — Three failures, one lifecycle
1. **Credit assessment:** slow, inconsistent, collateral-centric.
2. **Project monitoring:** late, paper-based, reactive.
3. **Financing access:** SMEs don’t know products or eligibility; applications stall on formalities.

These are not three products. They are **one evidence base used across the lifecycle**.

## Slide 4 — The solution
**Register → Verify → Assess → Match & apply → Approve → Monitor → Alert → Repay → Learn**
- Explainable credit assessment with affordability and human decision.
- Marketplace matching with transparent reasons and gaps before applying.
- Milestone monitoring with evidence hashing, expense anomaly screening and early-warning alerts.
- Works on basic phones and low bandwidth; assisted registration; English/Amharic labels.

## Slide 5 — Live demo (what judges will see)
1. SME owner logs in: cash-flow dashboard, explainable score **833 · Band A** for a real-like demo business (synthetic data).
2. Officer reviews the assessment, sees top factors and overrides with a recorded note.
3. SME browses matched opportunities, sees gaps, applies, tracks the timeline.
4. Monitoring officer opens a project: **delay risk, schedule variance, overdue milestones**, duplicate-invoice alert, evidence queue.
5. Borrower uploads a receipt photo: system hashes it, flags a duplicate upload, raises an alert.

## Slide 6 — AI that supports, not replaces, officers
- **Credit:** transparent logistic scorecard (23 features); synthetic ROC-AUC **0.75**, Brier 0.136 — *synthetic only*.
- **Delay risk:** Random Forest; synthetic ROC-AUC **0.72**, PR-AUC 0.56 — *synthetic only*.
- **Expense anomalies:** deterministic rules + Isolation Forest for review.
- Every score shows **factors, affordability (DSCR), data-quality confidence and risk flags**.
- Protected attributes excluded; officer decides and overrides are measured.
- Models will be re-fit and validated on real de-identified portfolios before any lending use.

## Slide 7 — Built for Ethiopia
- Mobile-first, small payload, no heavy dependencies; PostgreSQL or zero-setup SQLite demo.
- Fayda and mobile-money evidence are **optional confidence boosters**, not mandatory gates.
- Insecure or thin data lowers confidence, not automatic rejection.
- PDPL 1321/2024-aligned: consent with scope, purpose limitation, RBAC, audit trail, evidence hashing.
- Assisted registration and local language support for last-mile inclusion.

## Slide 8 — Why Birhan is different
- Not another loan app: connects **pre-loan evidence** and **post-loan accountability**.
- Eligibility shown **before** effort → better completion, less officer triage.
- Integrity checks built in (SHA-256, duplicate detection, GPS/date checks, duplicate invoice rules).
- Institution-ready governance: audit log, role scoping, model cards, honest disclaimers.
- No claim of being “first”; advantage is workflow integration and trusted evidence.

## Slide 9 — Impact framework (projected, not yet measured)
- Reach pilot: **300–500 SMEs**, ≥40% women-owned, ≥30% youth-owned, ≥50% outside Addis.
- Target **30–50% reduction** in officer hours per assessment; median decision ≤5 working days.
- ≥80% of active projects with verified reports every 45 days.
- ≥70% of alerts acknowledged within 3 working days.
- 100% of assessments explained; 100% of decisions audited; override rate published.
- Independent evaluation with baselines, disaggregated fairness monitoring.
*(All targets are projections to be validated — no fabricated outcomes.)*

## Slide 10 — Business model & sustainability
- Pilot funded by development/programme grant.
- Scale via institutional licence (DBE and partner institutions), per-assessment fees for partners, and optional assisted-registration services.
- Low infrastructure cost: small CPU models, modest PostgreSQL service, lightweight SPA.
- Avoid pricing that penalises tiny tickets.

## Slide 11 — Roadmap
- **0–6 weeks:** harden security, DPIA, PostgreSQL, object storage, SOPs.
- **Months 1–6:** DBE pilot, 2–4 regions, baseline + evaluation.
- **Months 6–12:** real-data model validation, consented bank/mobile-money connectors, SSO, product sync.
- **Year 2:** multi-partner (banks, MFIs, guarantees).
- **Year 3+:** national evidence-exchange infrastructure.

## Slide 12 — Risks & ask
**Top risks:** real-data model validity; data protection compliance; adoption/evidence quality.
**Mitigations:** human-in-the-loop decision support, DPIA/consent, co-designed simple workflows, staged gates.
**Ask from DBE:** a pilot window + product list; historical de-identified data under agreement; integration and identity contacts; compliance owner; pilot evaluation sponsor.
**Closing:** Birhan turns everyday business evidence into faster, fairer financing decisions and accountable projects — built for Ethiopia, ready to pilot.

---

*All demonstration data is synthetic. Model metrics are on synthetic data and do not establish real-world accuracy. No live bank, payment or identity integration is claimed.*
