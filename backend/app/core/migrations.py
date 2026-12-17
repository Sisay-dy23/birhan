"""Additive, idempotent database migrations.

`Base.metadata.create_all` creates new tables but does not add indexes to
tables that already exist. These statements are safe to run on every startup
and never delete or rewrite existing rows. They are valid on SQLite and
PostgreSQL.
"""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

log = logging.getLogger("birhan.migrations")

INDEXES: list[tuple[str, str, str]] = [
    ("ix_financial_records_sme_period", "financial_records", "sme_id, period"),
    ("ix_credit_assessments_sme_created", "credit_assessments", "sme_id, created_at"),
    ("ix_credit_assessments_status", "credit_assessments", "status"),
    ("ix_applications_sme_status", "applications", "sme_id, status"),
    ("ix_applications_status_created", "applications", "status, created_at"),
    ("ix_projects_sme_status", "projects", "sme_id, status"),
    ("ix_projects_risk_status", "projects", "risk_level, status"),
    ("ix_milestones_project_seq", "milestones", "project_id, seq"),
    ("ix_progress_reports_project_created", "progress_reports", "project_id, created_at"),
    ("ix_evidence_project_sha", "evidence_files", "project_id, sha256"),
    ("ix_evidence_project_status", "evidence_files", "project_id, verification_status"),
    ("ix_expenses_project_date", "expenses", "project_id, expense_date"),
    ("ix_expenses_project_invoice", "expenses", "project_id, invoice_number"),
    ("ix_alerts_status_severity", "alerts", "status, severity"),
    ("ix_alerts_project_status", "alerts", "project_id, status"),
    ("ix_alerts_dedupe_status", "alerts", "dedupe_key, status"),
    ("ix_repayments_project_due", "repayments", "project_id, due_date"),
    ("ix_repayments_project_status", "repayments", "project_id, status"),
    ("ix_audit_logs_entity", "audit_logs", "entity_type, entity_id"),
    ("ix_audit_logs_actor", "audit_logs", "actor_id, created_at"),
    ("ix_consent_grants_sme_purpose", "consent_grants", "sme_id, purpose"),
    ("ix_consent_grants_institution_status", "consent_grants", "institution_id, status"),
    ("ix_data_access_logs_sme_created", "data_access_logs", "sme_id, created_at"),
    ("ix_sme_documents_sme_category", "sme_documents", "sme_id, doc_category"),
    ("ix_sme_documents_sme_sha", "sme_documents", "sme_id, sha256"),
    ("ix_document_requests_sme_status", "document_requests", "sme_id, status"),
]

# Additive column migrations for tables that already exist. Each entry is
# (table, column, SQL type). Never drops or rewrites data.
COLUMNS: list[tuple[str, str, str]] = [
    ("users", "institution_id", "INTEGER"),
    ("financial_records", "verification_status", "VARCHAR(24)"),
    ("financial_records", "verification_note", "TEXT"),
    ("financial_records", "verified_by", "INTEGER"),
    ("financial_records", "verified_at", "TIMESTAMP"),
    ("financial_records", "authorized_source", "VARCHAR(160)"),
    ("financial_records", "authorized_ref", "VARCHAR(160)"),
]


def run_safe_migrations(engine: Engine) -> list[str]:
    """Create missing indexes/columns idempotently. Never deletes or rewrites rows."""
    applied: list[str] = []
    dialect = engine.dialect.name
    insp = __import__("sqlalchemy").inspect(engine)
    existing_columns: dict[str, set[str]] = {}
    for table in {t for t, _, _ in COLUMNS}:
        try:
            existing_columns[table] = {c["name"] for c in insp.get_columns(table)}
        except Exception:
            existing_columns[table] = set()
    with engine.begin() as conn:
        for table, column, coltype in COLUMNS:
            if column in existing_columns.get(table, set()):
                continue
            col_type = coltype
            if dialect == "postgresql" and coltype.upper() == "TIMESTAMP":
                col_type = "TIMESTAMP WITH TIME ZONE"
            try:
                conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {col_type}'))
                existing_columns.setdefault(table, set()).add(column)
                applied.append(f"{table}.{column}")
            except Exception as exc:  # pragma: no cover
                log.warning("Column migration skipped for %s.%s: %s", table, column, exc)
    with engine.begin() as conn:
        for name, table, cols in INDEXES:
            # SQLite and PostgreSQL both support CREATE INDEX IF NOT EXISTS.
            if dialect in ("sqlite", "postgresql"):
                stmt = f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ({cols})'
            else:  # pragma: no cover - fallback for other dialects
                stmt = f'CREATE INDEX "{name}" ON "{table}" ({cols})'
            try:
                if dialect in ("sqlite", "postgresql"):
                    conn.execute(text(stmt))
                    applied.append(name)
                else:  # pragma: no cover
                    existing = {i["name"] for i in __import__("sqlalchemy").inspect(engine).get_indexes(table)}
                    if name not in existing:
                        conn.execute(text(stmt))
                        applied.append(name)
            except Exception as exc:  # never block startup on a missing optional index
                log.warning("Index migration skipped for %s: %s", name, exc)
    return applied
