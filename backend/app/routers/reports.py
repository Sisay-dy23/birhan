import csv
import io
from datetime import date, datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models import (
    Alert,
    Application,
    AuditLog,
    CreditAssessment,
    EvidenceFile,
    Expense,
    Project,
    SME,
    User,
)
from app.services import audit

router = APIRouter(prefix="/reports", tags=["reports"])

REPORT_ROLES = ("admin", "credit_officer", "monitoring_officer")


@router.get("/impact")
def impact_summary(user: User = Depends(require_roles(*REPORT_ROLES)), db: Session = Depends(get_db)):
    smes = db.scalars(select(SME)).all()
    apps = db.scalars(select(Application)).all()
    projects = db.scalars(select(Project)).all()
    assessments = db.scalars(select(CreditAssessment)).all()
    alerts = db.scalars(select(Alert)).all()

    active = [p for p in projects if p.status in ("active", "at_risk", "planned")]
    cutoff = datetime.now(timezone.utc) - timedelta(days=45)
    active_with_recent_report = [
        p for p in active if any((r.created_at and r.created_at.replace(tzinfo=timezone.utc) >= cutoff) for r in p.reports)
    ]
    decision_days = [max(0.0, (a.decision_at - a.submitted_at).total_seconds() / 86400.0) for a in apps if a.decision_at and a.submitted_at]
    ack_hours = [
        (a.acknowledged_at - a.created_at).total_seconds() / 3600.0
        for a in alerts
        if a.acknowledged_at and a.created_at
    ]
    resolved = [a for a in alerts if a.status in ("resolved", "dismissed") and a.resolved_at and a.created_at]
    resolve_days = [(a.resolved_at - a.created_at).total_seconds() / 86400.0 for a in resolved]
    total_expenses = sum(len(p.expenses) for p in projects)
    flagged_expenses = sum(1 for p in projects for e in p.expenses if (e.anomaly_flags or []))
    repayments = [r for p in projects for r in p.repayments]
    due_repayments = [r for r in repayments if r.due_date <= date.today()]

    # Aggregate financial data-quality indicators across all businesses.
    from app.financial_quality import assess_data_quality

    dq_totals = {"verified": 0, "document_supported": 0, "self_reported": 0, "needs_review": 0, "missing": 0}
    dq_scores: list[int] = []
    sufficient = 0
    with_checks = 0
    for s in smes:
        q = assess_data_quality(s)
        dq_scores.append(int(q.get("score") or 0))
        if q.get("sufficient_for_assessment"):
            sufficient += 1
        if q.get("checks"):
            with_checks += 1
        vsum = q.get("verification_summary") or {}
        for k in dq_totals:
            dq_totals[k] += int(vsum.get(k) or 0)
    total_months = sum(dq_totals.values())
    data_quality = {
        "smes_total": len(smes),
        "smes_sufficient_for_assessment": sufficient,
        "smes_with_quality_checks": with_checks,
        "avg_quality_score": round(sum(dq_scores) / max(1, len(dq_scores)), 1),
        "months_verified": dq_totals["verified"],
        "months_document_supported": dq_totals["document_supported"],
        "months_self_reported": dq_totals["self_reported"],
        "months_needs_review": dq_totals["needs_review"],
        "months_missing": dq_totals["missing"],
        "verified_share_pct": round(100 * dq_totals["verified"] / max(1, total_months), 1),
        "document_supported_share_pct": round(100 * dq_totals["document_supported"] / max(1, total_months), 1),
        "note": "Computed from monthly records using four statuses: verified (authorized-source confirmation), document-supported (statement/document reviewed, not independently confirmed), self-reported, or needs human review. No live bank integration is connected.",
    }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Prototype analytics on synthetic demonstration data. These are NOT measured pilot outcomes.",
        "data_quality": data_quality,
        "reach": {
            "smes_registered": len(smes),
            "smes_verified": sum(1 for s in smes if s.verification_status == "verified"),
            "women_owned_smes": sum(1 for s in smes if s.women_owned),
            "youth_owned_smes": sum(1 for s in smes if s.youth_owned),
            "regions_covered": len({s.region for s in smes}),
            "underserved_share_pct": round(100 * sum(1 for s in smes if s.formalization != "formal" or s.collateral_value < 100_000) / max(1, len(smes)), 1),
        },
        "credit_assessment": {
            "assessments_completed": len(assessments),
            "smes_assessed": len({a.sme_id for a in assessments}),
            "median_application_decision_days": round(float(median(decision_days)), 2) if decision_days else None,
            "decided_applications": len(decision_days),
            "avg_credit_score": round(sum(a.credit_score for a in assessments) / max(1, len(assessments)), 1) if assessments else None,
            "assessments_with_risk_flags": sum(1 for a in assessments if a.risk_flags),
        },
        "financing": {
            "applications_submitted": len(apps),
            "applications_open": sum(1 for a in apps if a.status in ("submitted", "under_review", "info_requested")),
            "approved": sum(1 for a in apps if a.status == "approved"),
            "declined": sum(1 for a in apps if a.status == "declined"),
            "approval_rate_pct": round(100 * sum(1 for a in apps if a.status == "approved") / max(1, sum(1 for a in apps if a.status in ("approved", "declined"))), 1),
            "approved_value_etb": round(sum(a.amount_requested for a in apps if a.status == "approved"), 2),
            "project_value_etb": round(sum(p.approved_budget for p in projects), 2),
            "disbursed_etb": round(sum(p.disbursed_amount for p in projects), 2),
        },
        "monitoring": {
            "projects": len(projects),
            "active_projects": len(active),
            "projects_at_risk": sum(1 for p in active if p.status == "at_risk"),
            "projects_high_model_risk": sum(1 for p in active if p.risk_level == "high"),
            "active_projects_with_report_last_45d_pct": round(100 * len(active_with_recent_report) / max(1, len(active)), 1),
            "progress_reports": sum(len(p.reports) for p in projects),
            "evidence_files": sum(len(p.evidence) for p in projects),
            "evidence_flagged": sum(1 for p in projects for e in p.evidence if e.verification_status == "flagged"),
            "expenses_recorded": total_expenses,
            "expenses_flagged": flagged_expenses,
            "expense_flag_rate_pct": round(100 * flagged_expenses / max(1, total_expenses), 1),
            "repayment_instalments_due": len(due_repayments),
            "repayment_on_time_pct": round(100 * sum(1 for r in due_repayments if r.status == "paid") / max(1, len(due_repayments)), 1),
        },
        "alerts": {
            "total": len(alerts),
            "open": sum(1 for a in alerts if a.status in ("open", "acknowledged")),
            "high_severity_open": sum(1 for a in alerts if a.status in ("open", "acknowledged") and a.severity in ("high", "critical")),
            "resolved": len(resolved),
            "median_ack_hours": round(float(median(ack_hours)), 2) if ack_hours else None,
            "median_resolution_days": round(float(median(resolve_days)), 2) if resolve_days else None,
        },
        "transparency": {
            "officer_reviewed_assessments": sum(1 for a in assessments if a.review_decision),
            "officer_overrode_model_pct": round(
                100
                * sum(1 for a in assessments if a.review_decision and ((a.recommendation == "decline" and a.review_decision in ("approved", "conditional")) or (a.recommendation in ("approve", "approve_with_conditions") and a.review_decision == "declined")))
                / max(1, sum(1 for a in assessments if a.review_decision)),
                1,
            ),
            "audit_events": db.query(AuditLog).count(),
            "reasons_shown_for_every_assessment": True,
        },
    }


EXPORTS = {
    "smes": (
        SME,
        ["id", "business_name", "sector", "region", "city", "formalization", "employees", "women_owned", "youth_owned", "verification_status", "created_at"],
    ),
    "assessments": (
        CreditAssessment,
        ["id", "sme_id", "requested_amount", "tenor_months", "pd_score", "credit_score", "risk_band", "risk_label", "recommendation", "status", "review_decision", "created_at", "reviewed_at"],
    ),
    "applications": (
        Application,
        ["id", "ref", "sme_id", "opportunity_id", "amount_requested", "tenor_months", "status", "match_score", "submitted_at", "decision_at"],
    ),
    "projects": (
        Project,
        ["id", "sme_id", "title", "sector", "region", "approved_budget", "disbursed_amount", "start_date", "end_date", "status", "delay_risk", "risk_level"],
    ),
    "alerts": (
        Alert,
        ["id", "project_id", "sme_id", "alert_type", "severity", "title", "status", "created_at", "acknowledged_at", "resolved_at"],
    ),
}


@router.get("/export/{dataset}")
def export_csv(dataset: str, user: User = Depends(require_roles(*REPORT_ROLES)), db: Session = Depends(get_db)):
    if dataset not in EXPORTS:
        raise HTTPException(status_code=404, detail="Unknown export dataset")
    model, cols = EXPORTS[dataset]
    rows = db.scalars(select(model)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(cols)
    for r in rows:
        writer.writerow([getattr(r, c) for c in cols])
    audit(db, user, "report.exported", "report", dataset, {"rows": len(rows)})
    db.commit()
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="birhan-{dataset}-{date.today().isoformat()}.csv"'},
    )
