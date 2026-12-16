# 7. Impact Measurement Framework

> **Measured vs projected.** The prototype's `/api/reports/impact` page computes indicators from the **synthetic demonstration database** (e.g., 68 businesses, 9 projects, 10 alerts). These are **NOT measured pilot outcomes**. Every target in §7.3 is a **projected pilot target** to be tested and revised. No impact claim is made until real pilot data is collected.

## 7.1 Results chain

```
Inputs (platform, officers, partners)
  → Activities (registration, assessment, matching, monitoring, evidence review)
    → Outputs (assessments, decisions, approved value, reports, alerts)
      → Outcomes (time saved, completion, earlier intervention, transparency)
        → Impact (more viable SMEs financed, better project delivery, financial inclusion)
```

## 7.2 Indicator definitions (already computable in the platform)

| Indicator | Definition | Source in prototype |
|---|---|---|
| SMEs reached | Registered business profiles | `reach.smes_registered` |
| Verified SMEs | Profiles marked verified | `reach.smes_verified` |
| Underserved share | Women-owned or youth-owned / registered | `reach.women_owned_smes`, `reach.youth_owned_smes`, `underserved_share_pct` |
| Regions covered | Distinct regions with registered SMEs | `reach.regions_covered` |
| Credit assessment time | Elapsed time and officer effort per assessment (elapsed computed; effort requires time study) | `credit_assessment`, officer timestamps |
| Assessment completion | Assessments completed; share with reasons/factors | `assessments_completed`, `reasons_shown_for_every_assessment` |
| Application completion | Submitted applications / started drafts | `applications_submitted` (draft tracking to be added) |
| Decision time | Median days from submission to decision | `median_application_decision_days` |
| Approval rate & approved value | Approved / decided; total approved ETB | `financing.approval_rate_pct`, `approved_value_etb` |
| Monitoring timeliness | Share of active projects with a report in last 45 days | `active_projects_with_report_last_45d_pct` |
| Evidence coverage | Fraction of active milestones with evidence | computed in project risk |
| Early identification | At-risk projects detected before overdue; time from trigger to acknowledgement | `alerts`, `alerts.median_ack_hours` |
| Expense anomaly review | Share flagged; investigator-confirmed rate (needs pilot) | `expenses_flagged`, `expense_flag_rate_pct` |
| Repayment performance | On-time instalment share; overdue count | `repayment_on_time_pct`, `overdue_repayments` |
| Transparency | Officer reviewed share; override rate; audit events | `transparency.*` |
| Operational cost | Cost per assessment / per monitored project (pilot cost study) | finance records + time study (not yet collected) |

## 7.3 Projected pilot targets (12-month pilot, to be validated)

Assumptions to confirm: one DBE SME window, 2–4 regions, 3–5 credit officers, 3–4 monitoring officers, assisted registration agents. Targets are deliberately modest and measurable.

| Dimension | Baseline (to measure first) | Projected target | How measured | Status |
|---|---|---|---|---|
| Reach | 0 | 300–500 SMEs registered; ≥120 credit-assessed | Platform counts | Projected |
| Inclusion | To measure | ≥40% women-owned; ≥30% youth-owned; ≥50% from outside Addis Ababa among registered | Profile fields | Projected |
| Assessment time | To measure (time study) | 30–50% reduction in officer hours per assessment; median application decision ≤5 working days | Time study + timestamps | Projected |
| Application completion | To measure | +15–25 percentage points among assisted-registration users | Funnel counts | Projected |
| Monitoring | To measure | ≥80% of active projects with verified report every 45 days | Reports/evidence records | Projected |
| Early warning | To measure | ≥70% of alerts acknowledged within 3 working days; at-risk projects acted on before milestone overdue | Alert timestamps | Projected |
| Anomaly review | To measure | ≥60% of flagged expenses reviewed with documented outcome; track confirmed vs false positive | Alert resolution notes | Projected |
| Transparency | 0 | 100% of assessments have reasons; 100% of decisions have audit entries; officer override rate reported | Audit log | Projected |
| Cost | To measure | Lower cost per assessment/monitored project; target defined after baseline | Finance + time study | Projected |

## 7.4 Evaluation design

- **Baseline before launch:** time-and-motion, application funnel, monitoring frequency, portfolio repayment indicators, and a retrospective credit validation sample (lawfully obtained, de-identified).
- **Comparison:** staggered rollout or matched historical cohort; track changes in time, completion, monitoring timeliness and risk detection.
- **Qualitative:** interviews with officers and SME owners on usability, trust, perceived fairness and language barriers.
- **Fairness:** monthly monitoring of approval rates, score distributions, override rates and outcomes by gender, youth status, region and formality; investigate disparities.
- **Data hygiene:** define "active user", "verified report", "decision time" precisely before pilot; avoid metric gaming by requiring evidence verification, not merely submissions.
- **Independent review:** quarterly report compiled from platform exports plus qualitative evidence; distinguish outputs from outcomes.

## 7.5 From pilot to nationwide scaling

1. **Pilot (months 0–6):** one DBE window, 2–4 regions, 300–500 SMEs, standalone platform; validate workflow, evidence quality, and model fairness on real data.
2. **Institutional integration (months 6–12):** SSO, product catalogue sync, consented bank/mobile-money statement ingestion, credit bureau checks; on-premise/private-cloud deployment; officer training and SOPs.
3. **Multi-partner expansion (year 2):** partner MFIs/banks, partial-credit-guarantee schemes, regional development programmes; shared assessments with consent; additional languages.
4. **National infrastructure (year 3+):** API-based evidence exchange with authorised financial institutions and payment providers; standardised monitoring across development-finance institutions; open impact reporting.

**Scale prerequisites:** data-protection compliance (DPIA, retention, breach response), AML/KYC alignment, model risk governance, accessibility/localisation, operator training, sustainable funding (licence/fee/grant mix) and interoperable standards.

## 7.6 Risks to impact

- Adoption by officers and borrowers is the single largest determinant; if reporting feels like extra work, monitoring data will be sparse.
- Goodhart's law: once a metric drives funding, it can be gamed (e.g., submissions without substance); hence evidence verification and qualitative audits.
- If approvals shift mainly to already-served formal enterprises, inclusion impact is overstated; disaggregate all indicators.
- If the model reproduces historic exclusion, it harms rather than helps; fairness monitoring and officer override transparency are mandatory.
