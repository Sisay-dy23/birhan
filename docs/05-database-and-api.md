# 5. Database Schema & API Contracts

## 5.1 Entity-relationship overview

```
User 1───* SME 1───* FinancialRecord
              │
              ├───* CreditAssessment (created_by User, reviewed_by User)
              ├───* Application *───1 FundingOpportunity
              │         └───* ApplicationEvent
              ├───* Project 1───* Milestone
              │         ├───* ProgressReport 1───* EvidenceFile
              │         ├───* Expense
              │         ├───* Repayment
              │         └───* Alert
              └───* Alert

User 1───* AuditLog
```

## 5.2 Tables (SQLAlchemy models in `backend/app/models.py`)

| Table | Key columns | Purpose / notes |
|---|---|---|
| `users` | id, email (unique), password_hash, full_name, phone, role, organization, language, is_active, created_at | Roles: `sme`, `credit_officer`, `monitoring_officer`, `fi_partner`, `admin`. Passwords bcrypt-hashed |
| `smes` | id, user_id → users, business_name, sector, sub_sector, region, city, woreda, established_year, employees, description, phone, tin, license_number, has_license, formalization, fayda_linked, fayda_number, women_owned, youth_owned, owner_gender, owner_age, owner_experience_years, collateral_value, existing_debt, existing_monthly_repayment, digital_payments_share, mobile_money_months, savings_balance, supplier_concentration, seasonality_strength, verification_status, verification_notes, verified_by, verified_at, consent_given_at, data_sharing_scope, created_by_id, created_at | One business profile per owner account. Sensitive owner attributes stored but excluded from scoring features |
| `financial_records` | id, sme_id, period (YYYY-MM), revenue, operating_expenses, loan_repayments, cash_balance, digital_inflow, source, created_at | Unique per (sme, period, source). `source`: declared / bank_statement / mobile_money / assessor. Only staff can record verified sources |
| `credit_assessments` | id, sme_id, requested_amount, tenor_months, purpose, status, pd_score, credit_score, risk_band, risk_label, recommendation, model_version, metrics_snapshot (JSON), factors (JSON), risk_flags, data_quality, affordability, cashflow_summary, narrative, created_by, created_at, reviewed_by, review_decision, review_note, reviewed_at, final_amount, final_tenor | Stores the full explanation at decision time so it remains reproducible even if the model changes |
| `funding_opportunities` | id, title, provider, program_type, description, min_amount, max_amount, min_tenor, max_tenor, indicative_rate, collateral_requirement, sectors, regions, min_months_operating, requires_license, target_segments, requirements, is_active, created_at | Illustrative products; eligibility criteria are data-driven |
| `applications` | id, ref (BRH-YYYY-NNNN), sme_id, opportunity_id, amount_requested, tenor_months, purpose, status, assessment_id, match_score, assigned_officer_id, decision_note, submitted_at, decision_at, created_at, updated_at | Statuses: submitted → under_review → info_requested / approved / declined / withdrawn. Duplicate active application guard |
| `application_events` | id, application_id, actor_id, from_status, to_status, note, created_at | Immutable timeline |
| `projects` | id, sme_id, application_id, title, description, sector, region, approved_budget, disbursed_amount, start_date, end_date, status, delay_risk, risk_level, risk_factors (JSON), monitoring_officer_id, last_monitored_at, created_at | Created from an approved application; repayment schedule generated automatically |
| `milestones` | id, project_id, seq, title, description, planned_start, planned_end, planned_budget, progress_percent, status, verification_status, verified_by, verified_at, completed_at | Budget share is the basis for progress weighting |
| `progress_reports` | id, project_id, milestone_id, submitted_by, report_date, narrative, progress_percent, reported_spend, latitude, longitude, status, review_note, created_at | Borrower certifies accuracy; updates milestone progress |
| `evidence_files` | id, project_id, milestone_id, report_id, uploaded_by, stored_name, original_name, mime, size, doc_type, captured_at, latitude, longitude, sha256, verification_status, notes, created_at | Integrity checks: duplicate SHA-256, capture date after report date, photo without GPS |
| `expenses` | id, project_id, milestone_id, category, vendor, description, amount, expense_date, payment_method, invoice_number, recorded_by, anomaly_score, anomaly_flags (JSON), created_at | Scored by deterministic rules + Isolation Forest at write time |
| `alerts` | id, project_id, sme_id, application_id, alert_type, severity, title, message, status, assigned_to, acknowledged_by/at, resolved_by/at, resolution_note, metadata_json, dedupe_key (unique), created_at | Deduplicated via `dedupe_key`. Types include milestone_overdue, expense_anomaly, evidence_flag, repayment_overdue, project_delay_risk |
| `repayments` | id, project_id, due_date, amount_due, amount_paid, paid_date, status | Annuity schedule from approved budget, tenor and indicative rate |
| `audit_logs` | id, actor_id, actor_role, action, entity_type, entity_id, detail (JSON), created_at | Append-only security/decision trail |

Conventions: all currency in ETB; dates ISO-8601; JSON columns store snapshots and explanations; foreign keys indexed; `unique` constraints where duplicates are invalid (blanket constraints are added in the schema where required).

## 5.3 Production database note

- PostgreSQL connection string: `postgresql+psycopg://user:password@host:5432/birhan` via `DATABASE_URL`.
- The demo runs on SQLite for zero-setup judging; SQLAlchemy models are portable.
- Before production: introduce Alembic migrations, add partial indexes for open alerts/active projects, and consider row-level security or strict query scoping (application-layer scoping is already enforced).

## 5.4 API overview (`/api` prefix; OpenAPI at `/docs`)

### Auth & metadata
| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/auth/register` | Public | Creates SME owner + initial business profile; rate-limit in production |
| POST | `/auth/login` | Public | Returns JWT + user |
| GET | `/auth/me` | Authenticated | Current user |
| GET | `/meta/options` | Public | Sectors, regions, roles, sources, doc types |

### SMEs, financials, cash-flow
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/smes` | Staff own scope; SME own record | Staff can search/filter; FI partner scoped by applications |
| POST | `/smes` | SME (or staff on behalf) | One profile per SME owner |
| GET/PATCH | `/smes/{id}` | Owner or staff | Ownership enforced; 404 on unauthorised |
| POST | `/smes/{id}/consent` | Owner/staff | Records timestamp + scope |
| PATCH | `/smes/{id}/verification` | Credit officer/admin | verified / rejected / pending + notes |
| GET/POST | `/smes/{id}/financials` | Owner or staff | Upsert per period+source; SME cannot mark bank-verified |
| DELETE | `/smes/{id}/financials/{record_id}` | Owner | Cannot delete verified records |
| GET | `/smes/{id}/cashflow` | Owner or staff | Averages, volatility, liquidity, trend, 3-month forecast, quality score |

### Credit assessment
| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/smes/{id}/assessments` | Owner or credit/admin | Requires ≥3 months of records; stores factors, affordability, quality, model version |
| GET | `/smes/{id}/assessments` | Owner or staff | History |
| GET | `/assessments/{id}` | Owner or staff | Full explanation |
| POST | `/assessments/{id}/review` | Credit officer/admin | approved / conditional / declined / referred + note; audit logged; override measured |
| GET | `/model/credit/card`, `/model/delay/card`, `/model/artifacts/summary` | Authenticated | Model cards, metrics, disclaimers |

### Marketplace & applications
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/opportunities?for_sme=` | Authenticated | Returns match score, reasons and gaps when `for_sme` is supplied |
| POST/PATCH | `/opportunities`, `/opportunities/{id}` | Admin/credit | Product catalogue management |
| POST | `/applications` | SME | Checks consent, eligibility, product limits, duplicate active application; optionally runs assessment |
| GET | `/applications`, `/applications/{id}` | SME own / staff scope | Includes timeline and assessment summary |
| POST | `/applications/{id}/decision` | Credit officer/FI partner/admin | under_review / info_requested / approved / declined; enforces valid transitions and FI scoping |
| POST | `/applications/{id}/withdraw` | Applicant | From open states |
| POST | `/applications/{id}/resubmit` | Applicant | Only from info_requested |

### Projects, monitoring & evidence
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/projects`, `/projects/{id}` | SME own / staff scope | Detail includes milestones, reports, evidence, expenses, alerts, repayments, progress |
| GET | `/projects/{id}/risk` | Scoped viewer | Refreshes and returns delay risk, factors, progress, model info |
| POST | `/projects` | Credit/monitoring/admin | From approved application; validates milestones/budget; builds repayment schedule |
| POST | `/projects/{id}/milestones` | Credit/monitoring/admin | Add milestone |
| PATCH | `/projects/{id}/milestones/{mid}/verify` | Monitoring/admin | verified / returned + note |
| POST | `/projects/{id}/reports` | SME owner / monitoring/admin | Certified report; updates milestone progress; recomputes risk |
| POST | `/projects/{id}/reports/{rid}/evidence` | SME owner / monitoring/admin | Multipart upload; SHA-256, duplicate/date/GPS checks; raises alert if flagged |
| GET | `/evidence/{id}/file` | Scoped viewer | Audited download |
| PATCH | `/evidence/{id}/verify` | Monitoring/admin | verified / flagged + notes |
| POST | `/projects/{id}/expenses` | SME owner / project managers | Rule + anomaly screening; raises alerts |
| PATCH | `/projects/{id}/repayments/{rid}` | Credit/monitoring/admin | Record payment |
| PATCH | `/projects/{id}/status` | Credit/monitoring/admin | Validates completion rules (milestones done; outstanding balance requires admin) |

### Alerts, dashboards, reports, admin
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/alerts` | Scoped viewer | Filters: status, severity, project_id; FI partner scoped |
| PATCH | `/alerts/{id}` | SME acknowledge only; staff acknowledge/resolve/dismiss | Resolution/dismissal requires note |
| GET | `/dashboard` | Authenticated | Role-aware KPIs, charts, pipeline, recent alerts |
| GET | `/reports/impact` | Staff | Live indicators + explicit "not measured outcomes" disclaimer |
| GET | `/reports/export/{dataset}` | Staff | CSV for smes, applications, projects, assessments |
| GET/POST/PATCH | `/admin/users` | Admin | Create staff, change role, enable/disable |
| GET | `/admin/audit` | Admin | Audit trail |
| GET | `/admin/system` | Admin | Counts, storage, model versions, protection notes |

## 5.5 Error conventions

- `401` unauthenticated / invalid session; `403` role not permitted; `404` not found **or not visible to the caller**; `409` invalid state transition / duplicate; `400` validation or business rule failure; `422` schema validation.
- Error body: `{ "detail": "human-readable message" }`.
