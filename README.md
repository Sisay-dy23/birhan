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

### Trust, privacy & evidence-based verification (new)
- **SME Trust & Privacy Center** (`/app/trust`): explains why each data category is collected, shows what Birhan holds, who has access, full access/download/sharing history, consent history, optional connections, retention, subject-rights requests and the verification status of every financial record and document.
- **Specific, revocable sharing consent**: an SME chooses the exact financing institution and the exact categories it may see; withdrawal immediately removes the institution's access. Financing partners only see businesses that granted them an active sharing consent and are scoped to their own institution.
- **Transparent tax position**: Birhan does not determine tax liability, does not file with tax authorities and never requires tax documents. The UI and API also state that information is not immune from lawful disclosure.
- **Four verification statuses**: `verified` (only with an authorised-source confirmation reference), `document_supported` (reviewed, not independently confirmed), `self_reported`, and `needs_review`. Uploading a document never marks information verified; no live bank/mobile-money/tax/Fayda integration is claimed.
- **Evidence uploads** (PDF/PNG/JPEG/WebP ≤ 8 MB) are encrypted at rest (`BRHENC1` + Fernet); sensitive identifiers (TIN, licence number, Fayda number, phone) use field-level encryption. Reviewed/encrypted downloads are logged.
- **Verification workspace** for credit officers (`/app/verification`): consistency checks (revenue/expense swings, inflow vs revenue, gaps, duplicates, date/period and amount mismatches), document review with reasons, financial-record verification, and requests for additional documents. Human decisions always carry a reason and are audited.
- **Audit trail**: every access, download, consent change, sharing event and verification decision is written to `data_access_logs` and the main audit log.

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

27 backend tests cover authentication, RBAC, ownership isolation, assessment + review, registration → financials → consent → assessment → matching → application → decision workflow, progress reports/evidence integrity (duplicate + file-type rejection), expense anomaly alerts, alert actions, project creation from an approved application, dashboards, impact report disclaimer, model cards and CSV exports — plus the privacy/consent/verification suite (`tests/test_privacy_verification.py`): catalog transparency and tax/lawful-disclosure notices, Trust Center contents, institution-scoped consent grant/withdrawal, access logging, encrypted document upload/download, duplicate/future-date checks, four verification statuses, ‘verified’ requiring a real authorised source reference, document requests, privacy requests, and field-level encryption at rest.

### Demo accounts (password `Birhan@2026`)

| Role | Email | What to explore |
|---|---|---|
| SME owner | `selam@birhan.et` | Cash-flow dashboard, explainable score 833 (Band A), marketplace, applications, two projects (active + completed), evidence upload, Trust & Privacy Center with sharing consents and access history |
| SME owner (no licence, pending) | `tigist@birhan.et` | Pending verification, thinner records, in-review application |
| Credit officer | `credit@birhan.et` | Assessment queue, officer review, applications decisions, project conversion |
| Monitoring officer | `monitoring@birhan.et` | Project monitoring, evidence verification, alerts, repayments |
| FI partner | `fi@birhan.et` | Partner-scoped dashboard/applications; sees only businesses that shared with Development Bank of Ethiopia |
| Administrator | `admin@birhan.et` | Users, audit log, system/privacy, model cards, impact report, exports |

---

## Project structure

```
birhan/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, middleware, router registration
│   │   ├── core/              config, database, security (JWT/bcrypt), deps (RBAC)
│   │   ├── models.py          SQLAlchemy schema (20 tables incl. institutions, consent_grants, data_access_logs, sme_documents, document_requests)
│   │   ├── schemas.py         Pydantic request/response contracts
│   │   ├── services.py        audit, data-access logging, institution resolution, consent, repayment schedule, alerts
│   │   ├── privacy_policy.py  data categories, purposes, notices, subject rights (single source of truth)
│   │   ├── verification.py    evidence verification engine: four statuses + consistency/document checks
│   │   ├── financial_quality.py  monthly provenance summary powered by the verification engine
│   │   ├── core/crypto.py     field-level + whole-document encryption (Fernet)
│   │   ├── seed.py            synthetic demo dataset generator/seeder (incl. demo institutions, consents, encrypted docs)
│   │   ├── ml/                train.py (synthetic data + training), inference.py (scoring/risk/anomaly)
│   │   └── routers/           auth, smes, credit, marketplace, applications, projects, alerts, dashboard, admin, reports, privacy, verification
│   ├── artifacts/             trained joblib models + metrics JSON (synthetic data)
│   ├── tests/                 27 tests (test_api.py, test_upgrade.py, test_privacy_verification.py)
│   ├── uploads/               evidence files (demo placeholders + uploaded files)
│   ├── requirements.txt
│   └── birhan.db              seeded SQLite demo database
├── frontend/
│   ├── src/pages/             Landing, Login, Register, Dashboard, SmeProfile, TrustCenter, Verification, SmesList, Credit, Marketplace, Applications, Projects, ProjectDetail, Alerts, Analytics, Admin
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
- `FIELD_ENCRYPTION_KEY` — dedicated Fernet key material for field-level and document encryption (if unset, a key is derived from `JWT_SECRET`; set a separate key in production and store it outside the database).
- `DEMO_SEED=false` to disable automatic demo seeding in production.
- **Upgrade note:** existing SQLite/PostgreSQL databases are upgraded on startup by additive, idempotent migrations (new tables via `create_all`, missing columns/indexes via `run_safe_migrations`); no existing records are deleted or rewritten.

Implemented in the v1.1 upgrade: rate limiting, security headers, password policy, financial data-quality/provenance checks, human review requests, structured alert explanations, simulated integration adapters, admin privacy/consent overview, safe index migrations and the Birhan navy/gold/teal design system.

Implemented in the privacy & verification phase: field-level and document encryption, institutions + consent grants + data-access log + SME documents + document requests, Trust & Privacy Center, credit-officer Verification workspace, specific/revocable institution sharing consent, four verification statuses, consistency/duplicate/date/amount checks, tax and lawful-disclosure notices, and data-rights requests. See `docs/11-privacy-and-verification.md`. Remaining hardening before production (password reset/email verification, MFA for staff, Alembic migrations, object storage with KMS-managed keys, encrypted backups, automated retention/erasure workflows, signed DPIA and qualified Ethiopian legal review of privacy wording) is detailed in `docs/SYSTEM-UPGRADE-AND-AUDIT.md`, `docs/04-architecture.md` and `docs/08-implementation-roadmap.md`.

---

## Limitations & what would come next

- All data and ML metrics are synthetic; real-data validation under a DBE data-sharing agreement is the first production gate.
- Amharic coverage is limited to navigation/key labels in the prototype; full translation requires human translators.
- No live integrations with banks, mobile money, credit bureaus, tax authorities or Fayda — adapters are simulated, consent-gated mocks. Consequently no record is automatically shown as independently verified; only a credit officer recording a real authorised-source confirmation can set `verified`.
- Encryption keys in the prototype are configuration-managed (env); production should use a managed KMS/secret manager and key rotation. Legal wording is a design position aligned with PDPP principles, not legal advice — obtain qualified Ethiopian counsel review before production.
- Rate limiting is in-process (single worker); production needs a shared store such as Redis.
- SQLite + local disk uploads + single process are demo conveniences, not production deployment choices.
- Some monitoring computations run synchronously; background jobs and notifications are roadmap items.

See `docs/06-ai-methodology.md` for model limitations and lawful real-data acquisition, and `docs/09-risk-assessment.md` for risks and mitigations.
