# Birhan (ብርሃን) — SME Financing Intelligence Platform for Ethiopia

**DBE KAMA Cohort 1 · Competition-ready functional prototype**

Birhan (“light”) connects the entire SME financing lifecycle in one platform:

**SME registration → business verification → explainable credit assessment → financing matching & application → project approval → fund-utilisation monitoring → early-warning alerts → repayment tracking → performance analysis**

It directly addresses the Development Bank of Ethiopia’s KAMA challenge on collateral-centric appraisal while delivering the three required pillars: smarter SME credit assessment, intelligent project monitoring and digital financing access.

> **Honest data notice.** Every business, financial record, project, expense, alert and model result in this prototype is **synthetic** and clearly labelled in the UI. Model metrics (credit ROC-AUC 0.75, delay ROC-AUC 0.72) are measured on synthetic held-out data and **do not establish real-world accuracy**. No live bank, payment, credit-bureau or Fayda integration is claimed. No statistic is fabricated; the only published DBE figures cited come from the KAMA challenge page and are referenced in `docs/01-research-and-problem-validation.md`.

---

## What works (all functional, no dead buttons)

### Challenge A — Smarter SME credit assessment
- Business profile with formalisation, licence/TIN, Fayda link, collateral, existing debt, digital payment share, seasonality, supplier concentration, owner experience and consent scope.
- Monthly financial records (declared, or bank/mobile-money verified by staff), cash-flow analysis (averages, volatility, liquidity, trend, 3-month forecast, data-quality score).
- Explainable credit scorecard: credit score 300–850, PD, risk band A–E, plain-language narrative, factor log-odds contributions, all-factor expansion.
- Affordability: annuity instalment, DSCR, maximum sustainable instalment/amount, collateral coverage/gap.
- Risk flags and data-quality notes; thin data lowers confidence rather than auto-rejecting.
- Mandatory human review: approve / conditional / decline / refer with note, final amount/tenor; overrides tracked and audited.

### Challenge B — Intelligent project monitoring
- Convert approved applications into projects with milestones, approved budget and an auto-generated repayment schedule.
- Borrower progress reports (certified) update milestone progress; monitoring officers verify/return milestones.
- Evidence uploads (JPG/PNG/WebP/PDF/TXT ≤ 8 MB) with SHA-256 hashing, duplicate detection, capture-date and GPS checks; officer verification and audited downloads.
- Expense recording with anomaly screening: duplicate invoice, over-budget, category outlier, round amounts + Isolation Forest score; automatic deduplicated alerts.
- Project delay-risk model (Random Forest) with feature importances plus deterministic early-warning factors (schedule variance, overdue milestones, reporting/evidence gaps, budget gaps, repayment issues).
- Alert queue with acknowledge / resolve / dismiss and resolution notes.

### Challenge C — Digital financing access
- Financing marketplace with illustrative DBE and partner products, transparent requirements and terms.
- Eligibility matching with score, reasons and gaps **before** applying.
- Online applications with optional assessment, duplicate-active guard, timeline events, information requests, resubmission and withdrawal.
- Mobile-first responsive UI; English/Amharic navigation toggle; assisted-registration flag; low-bandwidth-friendly design.

### Dashboards, admin & reporting
- Role-aware dashboards for SME, credit officer, monitoring officer, FI partner and admin.
- Admin: create staff, change roles, enable/disable accounts, audit trail, system/data-protection view.
- Reports: live impact indicators (explicitly labelled synthetic demo, not measured outcomes), model cards, CSV exports.

---

## Tech stack

| Layer | Stack |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts, React Router |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0 |
| Database | SQLite (zero-setup demo; file `backend/birhan.db`) / PostgreSQL via `DATABASE_URL` |
| ML | scikit-learn, pandas, numpy, joblib |
| Security | JWT bearer sessions, bcrypt password hashing, RBAC + ownership checks, audit log, security headers, upload validation |

---

## Quick start

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed                 # creates SQLite DB + synthetic demo data (also auto-seeds on first start)
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/health>
- Models: artifacts are included in `backend/artifacts/`; to retrain from the synthetic generator run `python -m app.ml.train`.

### 2. Frontend (Vite + React)

```bash
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The Vite dev server proxies `/api` to `127.0.0.1:8000`.

### 3. Tests

```bash
cd backend
python -m pytest -q
```

10 API tests cover authentication, RBAC, ownership isolation, assessment + review, registration → financials → consent → assessment → matching → application → decision workflow, progress reports/evidence integrity (duplicate + file-type rejection), expense anomaly alerts, alert actions, project creation from an approved application, dashboards, impact report disclaimer, model cards and CSV exports.

### Demo accounts (password `Birhan@2026`)

| Role | Email | What to explore |
|---|---|---|
| SME owner | `selam@birhan.et` | Cash-flow dashboard, explainable score 833 (Band A), marketplace, applications, two projects (active + completed), evidence upload |
| SME owner (no licence, pending) | `tigist@birhan.et` | Pending verification, thinner records, in-review application |
| Credit officer | `credit@birhan.et` | Assessment queue, officer review, applications decisions, project conversion |
| Monitoring officer | `monitoring@birhan.et` | Project monitoring, evidence verification, alerts, repayments |
| FI partner | `fi@birhan.et` | Partner-scoped dashboard/applications |
| Administrator | `admin@birhan.et` | Users, audit log, system/privacy, model cards, impact report, exports |

---

## Project structure

```
birhan/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, middleware, router registration
│   │   ├── core/              config, database, security (JWT/bcrypt), deps (RBAC)
│   │   ├── models.py          SQLAlchemy schema (15 tables)
│   │   ├── schemas.py         Pydantic request/response contracts
│   │   ├── services.py        audit, repayment schedule, risk refresh, alerts, matching
│   │   ├── seed.py            synthetic demo dataset generator/seeder
│   │   ├── ml/                train.py (synthetic data + training), inference.py (scoring/risk/anomaly)
│   │   └── routers/           auth, smes, credit, marketplace, applications, projects, alerts, dashboard, admin, reports
│   ├── artifacts/             trained joblib models + metrics JSON (synthetic data)
│   ├── tests/                 20 API/security tests (test_api.py, test_upgrade.py)
│   ├── uploads/               evidence files (demo placeholders + uploaded files)
│   ├── requirements.txt
│   └── birhan.db              seeded SQLite demo database
├── frontend/
│   ├── src/pages/             Landing, Login, Register, Dashboard, SmeProfile, SmesList, Credit, Marketplace, Applications, Projects, ProjectDetail, Alerts, Analytics, Admin
│   ├── src/components/        Layout, reusable UI
│   ├── src/context/           AuthContext
│   └── src/lib/               API client, formatting, i18n labels
└── docs/
    ├── SYSTEM-UPGRADE-AND-AUDIT.md  production-readiness audit, changes, tests, limitations
    ├── WEBSITE-GUIDE.md         plain-language guide: purpose, users, how it works
    ├── website-guide.html       printable version of the guide
    ├── 01-research-and-problem-validation.md
    ├── 02-competitive-analysis-and-innovation.md
    ├── 03-solution-and-business-model.md
    ├── 04-architecture.md
    ├── 05-database-and-api.md
    ├── 06-ai-methodology.md
    ├── 07-impact-measurement-framework.md
    ├── 08-implementation-roadmap.md
    ├── 09-risk-assessment.md
    ├── 10-pitch-deck.md
    └── pitch-deck.html        styled standalone slide deck (printable to PDF)
```

---

## Configuration (production notes)

Copy `backend/.env.example` to `backend/.env` and set:

- `DATABASE_URL=postgresql+psycopg://user:password@host:5432/birhan` for PostgreSQL.
- `JWT_SECRET` — a strong random secret (never use the dev default).
- `CORS_ORIGINS` — exact frontend origin(s).
- `UPLOAD_DIR`, `ARTIFACT_DIR` — persistent storage paths.
- `DEMO_SEED=false` to disable automatic demo seeding in production.

Implemented in the v1.1 upgrade: rate limiting, security headers, password policy, financial data-quality/provenance checks, human review requests, structured alert explanations, simulated integration adapters, admin privacy/consent overview, safe index migrations and the Birhan navy/gold/teal design system. Remaining hardening before production (password reset/email verification, MFA for staff, Alembic migrations, private encrypted object storage, encrypted backups, retention/erasure automation, DPIA) is detailed in `docs/SYSTEM-UPGRADE-AND-AUDIT.md`, `docs/04-architecture.md` and `docs/08-implementation-roadmap.md`.

---

## Limitations & what would come next

- All data and ML metrics are synthetic; real-data validation under a DBE data-sharing agreement is the first production gate.
- Amharic coverage is limited to navigation/key labels in the prototype; full translation requires human translators.
- No live integrations with banks, mobile money, credit bureaus or Fayda — adapters in `backend/app/integrations.py` are simulated, consent-gated mocks.
- Rate limiting is in-process (single worker); production needs a shared store such as Redis.
- SQLite + local disk uploads + single process are demo conveniences, not production deployment choices.
- Some monitoring computations run synchronously; background jobs and notifications are roadmap items.

See `docs/06-ai-methodology.md` for model limitations and lawful real-data acquisition, and `docs/09-risk-assessment.md` for risks and mitigations.
