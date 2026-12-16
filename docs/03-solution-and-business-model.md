# 3. Solution, Value Proposition & Business Model

## 3.1 What Birhan is

**Birhan (ብርሃን, “light”)** is an integrated SME financing intelligence platform for Ethiopia. It connects:

**Register → Verify → Assess → Match & apply → Approve → Monitor → Alert & intervene → Repay → Learn**

One React + TypeScript frontend, one FastAPI backend, one relational database, and one set of machine-learning modules shared across the lifecycle.

## 3.2 Users and value proposition

| User | Job to be done | How Birhan helps | Value |
|---|---|---|---|
| SME owner / entrepreneur | Get suitable financing without weeks of paperwork | Guided profile, monthly records, eligibility gaps, explainable assessment, marketplace, application tracking, progress reporting | Faster, clearer access; fewer avoidable rejections |
| Credit officer | Appraise consistently and quickly | Structured evidence, cash-flow analysis, affordability, factor explanation, data-quality notes, review/override with notes | Lower cost-to-serve, defensible decisions |
| Monitoring officer | Know which projects need attention first | Risk-scored project list, milestones, reports, evidence verification, expense anomaly flags, alert queue | Earlier intervention; less manual chasing |
| FI partner / programme manager | Reach viable SMEs with new products | Product catalogue, matched applications, shared assessment context | Lower acquisition and appraisal cost |
| DBE leadership & development stakeholders | See reach, performance and impact | Portfolio dashboards, impact indicators, CSV exports, audit trail | Transparency and accountability |

## 3.3 Product scope in the prototype (all functional)

1. SME self-registration and business profile (formalisation, Fayda link, owner attributes, consents).
2. Monthly financial records (declared or verified sources) and cash-flow analysis with 3-month forecast.
3. Explainable credit assessment with risk band, PD, affordability/DSCR, risk flags, data-quality confidence and factor contributions.
4. Officer review with approve / conditional / decline / refer and audit trail.
5. Financing marketplace with eligibility matching (score, reasons, gaps) and online applications.
6. Application timeline with information requests, resubmission and withdrawal.
7. Conversion of approved applications into monitored projects with milestones and repayment schedule.
8. Borrower progress reports with certification, GPS, and evidence uploads (photos, receipts, PDFs).
9. Evidence integrity checks: SHA-256 hashing, duplicate detection, capture-date and GPS checks, officer verification.
10. Expense recording with anomaly screening (duplicate invoice, over-budget, category outlier, suspiciously round amounts) and alerts.
11. Early-warning alert queue with acknowledge / resolve / dismiss workflows.
12. Dashboards for SME, credit, monitoring and FI partner roles; admin user management, audit log, system/privacy view.
13. Impact/model transparency page and CSV exports.

## 3.4 Business model (options to validate with DBE)

Birhan is designed as **public-interest infrastructure** that can be funded through a mix of:

1. **Institutional SaaS / licence to DBE and partner institutions** — tiered by active borrowers or officer seats; predictable and aligned with value (time saved, portfolio monitored).
2. **Per-assessed-application fee** — small unit fee for partner banks/MFIs using Birhan assessments and monitoring for products outside DBE windows.
3. **Programme/development-grant funding for the pilot** — donor-funded technical assistance for financial inclusion; supports scale-up until fee revenue covers operations.
4. **Value-added services** — optional assisted registration and business-development support delivered by partner agents (not a prerequisite for access, to avoid harming inclusion).

**Unit economics to validate:** officer-hours per appraisal today vs with Birhan; cost per monitored project; partner willingness-to-pay per assessment. Avoid pricing that penalises small tickets — inclusion is part of the mission and the competition brief.

## 3.5 Sustainability & scale

- Start as a standalone layer with one institution (DBE) and a limited product set; prove workflow and monitoring value.
- Reuse a shared evidence base across products and partners with consent and access controls.
- Keep model and infrastructure costs modest: PostgreSQL, containerised FastAPI, lightweight SPA; models are small enough to run on a single server.
- Invest early in governance (DPIA, data-sharing agreements, audit, retention) so expansion to partner banks does not require re-architecture.
- See `docs/08-implementation-roadmap.md` for phased rollout and success gates.
