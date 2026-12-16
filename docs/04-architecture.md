# 4. System Architecture

## 4.1 Architectural goals

1. **One lifecycle, one evidence base** — registration, assessment, application, monitoring and repayment share the same relational model.
2. **Works in constrained environments** — mobile-first responsive UI, small payloads, no external CDN or paid service required; SQLite by default for zero-setup demonstration, PostgreSQL in production.
3. **Explainable and auditable** — every automated score stores its inputs, factors and model version; every consequential action writes an audit event.
4. **Secure by design** — authentication, RBAC, ownership checks, hashed passwords, content validation, security headers and audit logs.
5. **Affordable** — a single Python service and a static frontend can run on one modest server or container; ML models are small (`joblib` artifacts) and need no GPU.

## 4.2 High-level architecture

```
┌─────────────────────────────────────────────────────────────┐
│  React + TypeScript + Tailwind SPA (Vite build)             │
│  Landing · SME portal · Credit/Monitoring/FI console · Admin│
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTPS JSON / multipart (JWT)
┌───────────────────────────▼─────────────────────────────────┐
│  FastAPI application (REST /api/*)                          │
│  Middleware: CORS allowlist, security headers, no-store     │
│  Routers: auth, smes, credit, marketplace, applications,   │
│           projects, alerts, dashboard, reports, admin       │
│  Deps: JWT auth · role guards · SME ownership checks        │
│  Services: audit, repayment schedule, project state refresh,│
│            alert de-duplication, eligibility matching       │
│  ML inference: credit scorecard · delay-risk model ·        │
│                expense anomaly rules + Isolation Forest     │
└───────────────────────────┬─────────────────────────────────┘
                            │ SQLAlchemy 2.0
┌───────────────────────────▼─────────────────────────────────┐
│  PostgreSQL (production) / SQLite (demo)                    │
│  Users, SMEs, financials, assessments, opportunities,       │
│  applications/events, projects, milestones, reports,        │
│  evidence, expenses, alerts, repayments, audit logs         │
└─────────────────────────────────────────────────────────────┘
        Evidence files stored on local disk (bind-mounted volume)
```

## 4.3 Technology choices and justification

| Layer | Choice | Why |
|---|---|---|
| Frontend | React 18, TypeScript, Tailwind CSS, Vite, Recharts | Required stack; type safety; small bundle (~195 KB gzip JS in prototype build); Recharts gives responsive financial charts without a heavy BI dependency |
| Backend | Python 3, FastAPI, Pydantic v2 | Required stack; typed request/response schemas generated from Pydantic; async uploads; OpenAPI docs at `/docs` |
| ORM/DB | SQLAlchemy 2.0; PostgreSQL in production; SQLite default for demo | PostgreSQL specified for production; SQLite lets judges run the prototype with zero setup. Switching is a single `DATABASE_URL` environment variable |
| ML | scikit-learn, pandas, numpy, joblib | Required stack; transparent logistic scorecard and tree-based models; artifacts versioned on disk |
| Auth | JWT (HS256) with expiry; bcrypt password hashing; role guards | Stateless, simple to deploy; secrets via environment (`JWT_SECRET`) |
| Evidence uploads | Local filesystem with random stored names, MIME/size validation, SHA-256 hashes | Works offline; hashes prove integrity and detect duplicates; production would use private object storage |
| Audit | `audit_logs` table appended by services | Accountability for credit, verification, evidence and admin actions |

No unverified third-party service or live bank/mobile-money integration is used. All external institutional links are design/roadmap items, not prototype claims.

## 4.4 Request security flow

1. Client authenticates via `POST /api/auth/login`; receives a short-lived bearer JWT containing subject (user id) and role.
2. Each protected endpoint resolves the current user, verifies `is_active`, and loads the user from the database (so disabling an account takes effect immediately).
3. Role guards (`require_roles`) enforce credit/monitoring/admin boundaries. SME-owned resources are additionally scoped by `sme.user_id == current_user.id`; unauthorised records return **404** to avoid confirming existence.
4. FI partners see only opportunities/applications for their own organisation.
5. Uploads are limited to JPG/PNG/WebP/PDF/TXT up to 8 MB; filenames are replaced with random UUIDs; drained from disk only by authenticated users who can view the project.
6. Responses under `/api/` carry `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
7. Unexpected exceptions return a generic 500 body; stack traces are not exposed.

## 4.5 Privacy and data-protection design (PDPL 1321/2024 alignment)

- **Consent:** recorded with timestamp and scope (`credit_assessment`, `project_monitoring`, `data_retention_months`); applications are blocked until consent exists.
- **Purpose limitation & minimisation:** the SME profile collects only fields used by scoring, eligibility or monitoring; sensitive attributes (gender, age, region) are *excluded* from scoring features.
- **Data-subject access/correction:** SMEs can view and update their profile, add/delete unverified financial records, and view assessments; formal export/erasure workflow is a production item.
- **Auditability:** credit assessments, officer reviews, application transitions, verification decisions, evidence access/verification, expense flags, alert actions and admin changes are logged with actor, role and timestamp.
- **Retention:** the consent scope includes a retention period (84 months in demo); automated purge is roadmap work.
- **Encryption:** TLS termination at the reverse proxy and managed disk encryption in production are deployment requirements; passwords are never stored in plaintext.

## 4.6 Deployment topology (production target)

```
Internet ──TLS──▶ Reverse proxy (Nginx/Caddy, HSTS, rate limiting)
                   ├── Static SPA files (built `frontend/dist`)
                   └── /api → Gunicorn/Uvicorn (FastAPI) ×N workers
                                 ├── PostgreSQL (managed or replicated)
                                 └── Private object storage / encrypted volume for evidence
                                   Cron/worker: retention purge, backup, nightly project risk refresh
```

- Configuration through environment variables (`DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `UPLOAD_DIR`, `ARTIFACT_DIR`).
- Migrations via Alembic (create baseline before first production release).
- Offline/low-bandwidth deployment option: on-premise single node for a DBE pilot office with nightly encrypted backups.

## 4.7 Scalability path

- Stateless API workers behind a load balancer; sessions are JWT so no sticky sessions needed.
- PostgreSQL indexing on foreign keys, statuses and due dates; pagination for large lists (currently demo-scale lists).
- Evidence moved to object storage with signed URLs; SHA-256 stored in DB.
- Model training is batch/offline (`python -m app.ml.train`); inference is fast and CPU-only. A model registry/version table would manage frequent retraining.
- Monitoring computations (`refresh_project_state`, `assess_project_risk`) can move to a background job queue for large portfolios; currently synchronous for simplicity.

## 4.8 Prototype limitations

- SQLite default is not for concurrent production use.
- Local disk evidence storage and single-process JWT secret.
- No rate limiting, email verification, password reset or MFA yet.
- No background scheduler for alerts/retention.
- No pagination on list endpoints at demo scale.
- All data and ML metrics are synthetic; see `docs/06-ai-methodology.md`.
