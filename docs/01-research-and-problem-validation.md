# 1. Research, Problem Validation & Ethiopian Context

> **Evidence discipline.** Figures below are attributed to the sources named. Anything not sourced is labelled as a design assumption or a hypothesis to validate during a pilot. No dataset, accuracy figure or pilot result in this project is fabricated.

## 1.1 The challenge DBE actually published

The Development Bank of Ethiopia (DBE) KAMA Cohort 1 enterprise brief — *“Appraisals on current evidence”* — frames the core problem as collateral-centric appraisal: it reports that **94 of every 100 loans require collateral**, that **42.8% of small firms cite collateral as a barrier**, and that **91,615 collateral-registry notices** exist in the system. The brief asks for solutions that let DBE appraise enterprises on current, verifiable evidence rather than only on collateral.

Source: KAMA enterprise challenge page — <https://apply.kama.et/enterprises/development-bank-of-ethiopia> (accessed for this project).

**Implication for Birhan.** The winning intervention is not another loan application form. It is a way to *generate trustworthy evidence* about a business and its project — cash flows, digital payments, tax/licence status, field evidence — and then use that evidence consistently across appraisal and post-disbursement monitoring. That is exactly the integrated lifecycle Birhan implements.

## 1.2 Three interconnected failures

| Failure | What happens today (hypothesis to validate with DBE staff) | Cost |
|---|---|---|
| **Appraisal bottleneck** | Thin financial records, manual spreadsheets, repeated document requests, inconsistent judgement between officers | Days-to-weeks per application; viable firms excluded; high cost-to-serve on small tickets |
| **Monitoring gap** | Paper reports, infrequent site visits, spending reviewed after the fact | Delayed detection of stalled projects, cost overruns and diverted funds |
| **Access gap** | SMEs do not know which products exist or whether they qualify; applications fail on avoidable formalities | Low application completion, discouraged borrowers, unused facilities |

These three failures are connected: the same verified business data and the same project record can power appraisal, matching and monitoring. Treating them as separate systems is the root cause of duplicated effort.

## 1.3 Ethiopian context checklist

### Financial inclusion and SME finance
- Ethiopia’s financial sector is bank-dominated, with a large share of credit historically directed to government and large enterprises; SMEs report collateral and documentation as principal barriers (consistent with DBE’s published challenge figures).
- Informal and semi-formal enterprises often lack audited accounts and formal credit histories, but increasingly leave digital traces through mobile money, wholesale payments and tax registration.
- **Design consequence:** assessment must work with 3–12 months of self-declared records, then *upgrade confidence* when bank statements or mobile-money records are supplied. Thin data must lower confidence, not silently produce a harsh score.

### Payments and identity
- **Fayda** (National ID) enrolment and **mobile money** (notably Telebirr and bank mobile wallets) are expanding. The prototype treats Fayda linkage and mobile-money history as *optional confidence signals*, never as mandatory gates — exclusion from digital ID must not exclude a business.
- **No live integration is claimed.** Birhan stores a Fayda reference and a declared digital-payment share and accepts statements as records. A production deployment would require formal integration agreements and consent.

### Infrastructure
- Mobile-first usage, intermittent connectivity and low-end devices are the norm outside major cities. The frontend is a responsive React SPA with compact tables and charts, no heavy media, and can be served behind a service worker/caching layer in production. Forms are short and progressive (`My business` → records → assessment → apply).
- Power and connectivity constraints make *assisted registration* essential: field officers and business development agents need to register and upload evidence on behalf of entrepreneurs with limited digital literacy.

### Language and accessibility
- Working languages include Amharic, Afaan Oromo, Tigrinya, Somali and others. The prototype ships an English/Amharic UI toggle for navigation and key labels and stores a preferred language on the user account; translation of all content and additional languages is a pilot-phase task requiring human translators.
- Plain-language factor labels and numeric values are preferred over opaque jargon; colour is never the only signal.

### Data protection and cybersecurity
- **Ethiopia’s Personal Data Protection Proclamation No. 1321/2024** establishes obligations for lawful processing, purpose limitation, data-subject rights and security safeguards. Birhan is designed around these principles:
  - explicit consent recorded with a timestamp and scope (`data_sharing_scope` on the SME);
  - purpose-limited processing (credit assessment and project monitoring);
  - data minimisation and role-based access (SMEs see only their own data; staff see only what their role requires; FI partners see only their programmes);
  - audit logging of decisions, verification, evidence access and admin changes;
  - passwords hashed (bcrypt), API access via short-lived signed JWTs, security headers, upload type/size limits and SHA-256 evidence hashing.
- **Gap to close before production:** formal data-retention/deletion automation, encryption-at-rest management, DPIA sign-off, lawful basis mapping for each data source, and breach-response procedures. These are listed in the roadmap.

### Regulation and responsible lending
- Banking regulation and supervisory expectations around credit risk, consumer protection and fairness are evolving. Birhan is explicitly **decision support**: the model produces a recommendation, factors, affordability indicators and data-quality notes; an authorised officer records a decision and note, and overrides are measured.
- Product terms in the marketplace are illustrative; any real product must come from an authorised provider with approved terms.

## 1.4 Problem validation plan (pilot, not yet run)

Because no pilot has been conducted, the following are **hypotheses with proposed measures**, not results:

1. **Appraisal time:** time-and-motion study of 30–60 applications before vs after introducing Birhan, measuring officer hours and elapsed days to decision.
2. **Completion:** share of started applications reaching submission; target improvement among assisted-registration users.
3. **Monitoring:** share of active projects with a verified progress report in the last 45 days; time from anomaly to officer acknowledgement.
4. **Credit quality:** retrospective validation of score bands against observed repayment on a historical, lawfully obtained portfolio — not the synthetic data.
5. **Exclusion:** compare approval/decline patterns across women-owned, youth-owned and informal firms at similar risk to detect unfair disparity.

## 1.5 What would make this fail (critical assumptions)

- If DBE’s real bottleneck is *budget allocation* or *board approvals* rather than appraisal evidence, faster assessment alone will not shorten time-to-finance.
- If field officers will not upload evidence or SMEs will not submit monthly reports, monitoring benefits collapse. Incentives and simplicity matter more than model accuracy.
- If synthetic-style factors do not hold on real repayment data, the scorecard is not credit-ready; it must be re-fit and validated on real portfolios.
- Connectivity and device constraints must be tested in the target regions, not assumed away.

## 1.6 Sources

- Development Bank of Ethiopia KAMA challenge brief: <https://apply.kama.et/enterprises/development-bank-of-ethiopia>
- Personal Data Protection Proclamation No. 1321/2024 (Federal Negarit Gazette) — referenced as the legal baseline for consent, purpose limitation and security.
- Further sources (World Bank/IFC MSME finance gap, Global Findex, NBE directives, Fayda/Telebirr adoption figures) should be pulled and cited before any public pitch; this document deliberately omits numbers not verified during the build.
