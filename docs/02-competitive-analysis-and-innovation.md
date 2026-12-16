# 2. Competitive Analysis & Highest-Impact Innovation

## 2.1 What already exists in Ethiopia (and what it leaves unsolved)

| Category | Examples | What they do well | Gap Birhan addresses |
|---|---|---|---|
| Core banking & loan origination | Commercial banks, DBE internal systems, Microfinance institutions | Hold accounts, collateral records and loan books; proven origination workflows | Appraisal is still document- and collateral-heavy; alternative evidence is not systematically used; monitoring is manual |
| Mobile money / wallets | Telebirr, bank wallets | Payments, transfers, growing merchant footprints | Transaction history is rarely converted into structured, consented appraisal evidence for SME credit; no project-monitoring layer |
| Credit information | Credit bureaus / registry systems | Repayment history for formal borrowers | Thin-file SMEs are invisible; information is not connected to pre-application eligibility or post-loan monitoring |
| Digital lending apps / MFI apps | Various fintech and MFI pilots | Fast small loans using app-based data | Mostly consumer or merchant cash advances; little deep SME appraisal, project monitoring or integration with a development bank’s lifecycle |
| Project management tools | Generic software, spreadsheets | Task tracking | Not built around loan covenants, evidence verification, budget-vs-progress monitoring or loan-officer alerts |

**We do not claim Birhan is the “first” or “only” system.** Public information does not support such a claim, and many institutions run internal digital initiatives. The opportunity is a *specific integration* that appears underserved: **one evidence base spanning appraisal and post-disbursement monitoring for collateral-constrained SMEs.**

## 2.2 The highest-impact innovation

**Core innovation: a continuous “evidence-to-accountability” layer for SME lending.**

1. **Alternative-evidence scorecard with transparency by default.** Every assessment exposes affordability (DSCR), data-quality confidence, risk flags and the top log-odds factors in plain language. Officers can override with a recorded reason; overrides are tracked.
2. **Monitoring that reuses the same data.** Approved applications convert into projects with milestones, repayment schedules, evidence uploads, expense records and early-warning alerts. The appraisal is not thrown away at disbursement.
3. **Eligibility before effort.** The marketplace shows match score, reasons and gaps *before* an SME spends time applying, improving completion rates and reducing officer triage load.
4. **Built for the last mile.** Low-bandwidth UI, assisted registration, optional digital-ID and mobile-money evidence (not mandatory), English/Amharic labels.
5. **Institution-ready governance.** RBAC, audit log, evidence hashing, duplicate-receipt detection, human-in-the-loop decisions and model cards with honest synthetic-data disclaimers.

## 2.3 Why DBE would adopt it

- Directly answers DBE’s published KAMA challenge on collateral-centric appraisal.
- Reduces cost-to-serve for small tickets by shortening document collection and standardising appraisal.
- Gives monitoring officers a prioritised queue instead of scattered follow-ups, protecting loan quality after disbursement.
- Fits existing institutional reality: it does not require replacing the core banking system; it can start as a standalone appraisal and monitoring layer and later exchange data via APIs.
- Produces portfolio and impact reporting useful for development stakeholders.

## 2.4 Sustainable advantage and integration path

| Stage | Integration | Why it compounds |
|---|---|---|
| Pilot | Standalone; CSV/API import of products; manual officer onboarding | Proves workflow value without core-system risk |
| Phase 2 | SSO with staff directory; product catalogue sync from core banking/loan system | Becomes part of daily officer workflow |
| Phase 3 | Consented data connectors: bank statements, mobile-money records, credit bureau, Fayda verification | Improves evidence quality and decision speed |
| Phase 4 | Partner banks/MFIs and guarantee programmes use shared assessments with permission | Scales beyond DBE; network effects on evidence quality |

**Moat is operational, not algorithmic:** workflow integration, trusted evidence history, officer adoption and governed data partnerships. Model code itself is replicable; institutional trust and data governance are not.

## 2.5 What would make this different in a demo room

- A live assessment showing *why* a score moved — and a human officer decision with a recorded override.
- A borrower submitting a GPS-tagged receipt photo; the system hashes it, flags a duplicate upload, and raises an alert automatically.
- An officer seeing a project’s delay risk and expense anomalies on one screen, with the repayment schedule beside it.
- Full traceability from registration to repayment in one auditable timeline.
