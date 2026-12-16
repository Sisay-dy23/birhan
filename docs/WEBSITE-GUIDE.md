# Birhan Website Guide

**Birhan (ብርሃን, “light”) — SME Financing Intelligence Platform for Ethiopia**

This guide explains, in plain language:

1. Why the website was created
2. What problem it solves
3. Who it serves and how many people/groups it addresses
4. How the website works, step by step
5. What is real vs what is demonstration data
6. How to sign in and try it

A browser-friendly, printable version of this guide is available at `docs/website-guide.html`.

---

## 1. Why Birhan was created

Birhan was created for the **Development Bank of Ethiopia (DBE) KAMA Cohort 1** challenge. DBE’s published challenge brief, *“Appraisals on current evidence”*, describes a financing system that depends heavily on collateral:

- **94 out of 100 loans require collateral**
- **42.8% of small firms say collateral is a barrier**
- **91,615 collateral-registry notices** exist in the system

Source: <https://apply.kama.et/enterprises/development-bank-of-ethiopia>

The point is not that collateral is useless. The point is that many viable Ethiopian businesses cannot provide it, even when they have real customers, real cash flow and real ability to repay. At the same time, banks spend a long time collecting documents and checking projects manually.

Birhan was created to connect **the evidence a business already has** — revenue, expenses, mobile-money or bank records, licences, project reports, receipts and photos — into one system that supports:

- faster and fairer credit assessment,
- easier access to suitable financing, and
- continuous monitoring of financed projects.

Instead of building three separate tools, Birhan connects the whole lifecycle in one platform.

---

## 2. What problem it solves

### Problem A — SME credit assessment is slow, collateral-focused and inconsistent

Many SMEs have:

- limited formal financial records,
- no long credit history,
- little or no collateral, and
- documents that are difficult to verify.

Birhan helps by:

- analysing monthly cash flow, revenue stability, expenses, existing debt and repayment capacity;
- using optional digital-payment, Fayda and formality signals as confidence boosters — not mandatory gates;
- producing an **explainable credit score** with risk band, probability of default and affordability (DSCR);
- showing plain-language reasons for the score and flagging data-quality gaps;
- keeping a human credit officer in charge of the final decision, with overrides recorded and audited.

### Problem B — Project monitoring is reactive and paper-based

After a loan is approved, banks need to know whether the project is actually progressing and whether money is being used properly. Birhan helps by:

- turning approved applications into monitored projects with milestones and budgets;
- letting borrowers submit progress reports with photos, receipts and GPS-tagged evidence;
- checking for duplicate files, missing location data and date inconsistencies;
- screening expenses for duplicate invoices, over-budget spending and unusual patterns;
- scoring project delay risk and raising early-warning alerts so officers can intervene sooner.

### Problem C — SMEs struggle to discover and access financing

Many business owners do not know which financing products exist, whether they qualify, or why an application fails. Birhan helps by:

- providing a mobile-friendly financing marketplace;
- showing a match score, reasons for the match and gaps to close before applying;
- allowing online applications and tracking;
- supporting assisted registration for entrepreneurs with limited digital literacy;
- offering English/Amharic navigation labels in the prototype, with more languages planned.

---

## 3. Who the website serves

### Direct users

| User group | What they use Birhan for |
|---|---|
| **SME owners and entrepreneurs** | Register their business, record financials, check credit readiness, find suitable financing, apply, track applications, submit project reports and evidence |
| **Credit officers** | Review assessments, inspect factors and affordability, approve, decline, refer or set conditions, convert approved applications into projects |
| **Monitoring officers** | Track project progress, verify evidence, review risk alerts and repayment schedules |
| **FI partners / partner institutions** | View and manage applications for their own financing programmes |
| **Administrators** | Manage staff accounts and roles, review the audit trail, inspect system and data-protection settings, export reports |

### Target beneficiaries

Birhan is designed especially for businesses that are often underserved by traditional lending:

- **Women-owned enterprises**
- **Youth-owned enterprises**
- **Informal and semi-formal businesses** without audited accounts
- **Businesses with little or no collateral**
- **Enterprises outside Addis Ababa**, in regional cities and towns

### How many people does it address?

The exact number of Ethiopian SMEs that could eventually use Birhan is **not estimated in this project**, because that requires an official national baseline. For a competition pitch, use the latest official census, NBE, or World Bank/IFC figures and cite them properly.

What the project *does* state honestly:

- **Potential reach:** every SME and entrepreneur in Ethiopia that seeks financing, plus the loan and monitoring officers at DBE and partner financial institutions.
- **Pilot target (projected, not yet measured):** 300–500 SMEs registered in the first 12-month pilot, with at least 40% women-owned, at least 30% youth-owned and at least 50% outside Addis Ababa.
- **Direct operational users in a pilot:** a small team of credit officers, monitoring officers, FI partner users, administrators and assisted-registration agents.
- **Indirect beneficiaries:** employees, suppliers, farmers, cooperatives and communities connected to financed SMEs.

These are **planned targets**, not achieved results. The prototype itself currently contains only synthetic demonstration data (67 business profiles, sample applications, projects, alerts and assessments), clearly labelled in the website.

---

## 4. How the website works

The core lifecycle is:

**SME registration → business verification → credit assessment → financing matching & application → project approval → monitoring → early-warning alerts → repayment tracking → performance analysis**

### 4.1 Landing page

The public home page explains:

- the problem and the three challenges,
- how the lifecycle connects,
- who benefits, and
- an honest data notice that all demonstration data is synthetic.

From here you can **Sign in** or **Get started** to register a business.

### 4.2 SME portal

After signing in as a business owner, the SME can:

1. **View the dashboard** — credit score, verification status, applications, projects, cash-flow chart, alerts and repayment schedule.
2. **Complete “My business”** — business details, sector, region, employees, licence/TIN, Fayda link, collateral, existing debt, digital-payment share and consent.
3. **Add monthly financial records** — revenue, operating expenses, loan repayments, cash balance and digital inflow for at least 3 months (12 months recommended).
4. **Run a credit assessment** — choose amount, tenor, purpose and indicative rate; see the score, risk band, affordability, data-quality notes and factor explanations.
5. **Browse the financing marketplace** — see matched opportunities, match percentage, reasons, gaps and requirements; apply online.
6. **Track applications** — view status, timeline, decision notes, request for information, resubmit or withdraw.
7. **Monitor projects** — submit progress reports, upload evidence (photos, receipts, PDFs), record expenses and view repayment schedules.
8. **View and acknowledge alerts** — alerts about their projects and what is needed.

### 4.3 Credit officer workflow

1. Sign in with a credit officer account.
2. Open **Businesses** to search/filter SME profiles and review verification details.
3. Open **Credit assessment** — run an assessment or open an existing one.
4. Review:
   - credit score and risk band,
   - probability of default,
   - top factors increasing or reducing risk,
   - affordability (monthly instalment, DSCR, sustainable amount),
   - collateral coverage and data-quality notes.
5. Record a decision: **approve**, **approve with conditions**, **decline** or **refer**, with a required note.
6. Open **Applications** to move applications through review, request more information, approve or decline.
7. Convert an approved application into a monitored project with a title, budget, dates and milestone.

### 4.4 Monitoring officer workflow

1. Sign in with a monitoring officer account.
2. Open **Projects** to see all projects with risk level and delay risk.
3. Open a project to see:
   - approved budget and disbursed amount,
   - actual progress vs expected progress,
   - spend vs budget,
   - early-warning risk factors,
   - milestones and verification status,
   - progress reports and attached evidence,
   - flagged expenses and their reasons,
   - alerts and repayment schedule.
4. Verify or return milestones.
5. Verify or flag uploaded evidence.
6. Acknowledge, resolve or dismiss alerts with a note.
7. Record repayments or update project status.

### 4.5 FI partner workflow

Partner institution users see a scoped dashboard and only applications/alerts connected to their own organisation’s financing programmes.

### 4.6 Administrator workflow

Administrators can:

- create staff accounts and change roles,
- enable or disable accounts,
- view the audit trail of decisions, evidence access and admin actions,
- inspect system counts, database dialect, model versions and data-protection notes,
- open **Reports & models** for model cards, impact indicators and CSV exports.

### 4.7 Reports, models and transparency

The **Reports & models** page shows:

- live synthetic-demo indicators (businesses reached, applications, approvals, monitoring stats, alerts),
- credit model card with metrics and top scorecard coefficients,
- delay-risk model card with feature importances,
- export buttons for SMEs, applications, projects and assessments.

All model metrics are from **synthetic training data** and are explicitly labelled as not establishing real-world accuracy.

---

## 5. What is real and what is demonstration data

### Real and working
- All website features and workflows described above.
- Authentication, role-based access control and audit logging.
- Database schema covering the whole lifecycle.
- Credit, delay-risk and expense-anomaly logic.
- Evidence hashing, duplicate detection and verification workflow.
- CSV exports and reporting.

### Demonstration only
- Every business, financial record, application, project, alert, expense and evidence file in the demo.
- The machine-learning models are trained on synthetic generated data. Their displayed metrics (credit ROC-AUC ≈ 0.75, delay ROC-AUC ≈ 0.72) are synthetic-data metrics only.
- Financing products and rates are illustrative.
- No live connection to banks, mobile money, credit bureaus or Fayda exists.

---

## 6. How to open and use the website

### If the servers are already running
- Website: **http://127.0.0.1:5173**
- API docs: **http://127.0.0.1:8000/docs**

### Start from scratch

**Backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

### Demo accounts

Password for every demo account: **`Birhan@2026`**

| Role | Email |
|---|---|
| SME owner | `selam@birhan.et` |
| SME owner (pending verification) | `tigist@birhan.et` |
| Credit officer | `credit@birhan.et` |
| Monitoring officer | `monitoring@birhan.et` |
| FI partner | `fi@birhan.et` |
| Administrator | `admin@birhan.et` |

### Suggested first demonstration path

1. Sign in as `selam@birhan.et` — view dashboard, financials and credit score explanation.
2. Sign in as `credit@birhan.et` — review an assessment and an application.
3. Sign in as `monitoring@birhan.et` — open a project, inspect alert/risk flags and verify evidence.
4. Sign in as `admin@birhan.et` — check audit trail, model cards, impact page and exports.

---

## 7. Short version for a pitch

> Birhan is an integrated SME financing intelligence platform built for DBE KAMA Cohort 1. It addresses Ethiopia’s collateral-centric lending problem by turning everyday business evidence — cash flow, digital payments, project reports, receipts and field photos — into faster, explainable credit assessments and continuous project monitoring. It serves SME owners, credit officers, monitoring officers, partner institutions and administrators, with a focus on women-owned, youth-owned, informal and regional businesses. All prototype data is synthetic; real-world validation with DBE is the next step.
