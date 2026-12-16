from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import STAFF_ROLES, get_current_user
from app.ml.inference import analyze_cashflow, assess_project_risk
from app.models import (
    Alert,
    Application,
    CreditAssessment,
    FundingOpportunity,
    Milestone,
    Project,
    Repayment,
    SME,
    User,
)
from app.routers.alerts import alert_to_dict
from app.schemas import DashboardOut

router = APIRouter(tags=["dashboard"])

SECTORS_ORDER = [
    "Agriculture & Agro-processing",
    "Manufacturing & Textiles",
    "Retail & Wholesale Trade",
    "Construction & Materials",
    "Transport & Logistics",
    "Hospitality & Tourism",
    "ICT & Professional Services",
    "Health & Education Services",
]


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "sme":
        return _sme_dashboard(user, db)
    return _staff_dashboard(user, db)


def _sme_dashboard(user: User, db: Session) -> dict:
    sme = db.scalar(select(SME).where(SME.user_id == user.id).order_by(SME.created_at))
    if sme is None:
        return {"role": user.role, "kpis": {}, "portfolio": {}, "charts": {}, "recent_alerts": [], "pipeline": {}}
    assessments = sorted(sme.assessments, key=lambda a: a.created_at)
    latest = assessments[-1] if assessments else None
    apps = sorted(sme.applications, key=lambda a: a.created_at, reverse=True)
    projects = sorted(sme.projects, key=lambda p: p.created_at, reverse=True)
    alerts = db.scalars(select(Alert).where(Alert.sme_id == sme.id).order_by(Alert.created_at.desc()).limit(8)).all()
    open_alerts = [a for a in alerts if a.status in ("open", "acknowledged")]
    cf = analyze_cashflow(sme)

    # Next repayment
    next_repayment = None
    outstanding = 0.0
    for p in projects:
        for r in p.repayments:
            if r.amount_paid < r.amount_due:
                outstanding += r.amount_due - r.amount_paid
                if next_repayment is None or (r.due_date >= date.today() and (next_repayment["due_date"] is None or r.due_date < next_repayment["due_date"])):
                    next_repayment = {"project": p.title, "due_date": r.due_date, "amount_due": r.amount_due, "status": r.status}
    # Allow past-due to surface first
    overdue = [
        {"project": p.title, "due_date": r.due_date, "amount_due": r.amount_due, "status": r.status}
        for p in projects
        for r in p.repayments
        if r.status in ("late", "missed") and r.amount_paid < r.amount_due
    ]
    if overdue:
        next_repayment = overdue[0]

    kpis = {
        "sme_id": sme.id,
        "business_name": sme.business_name,
        "verification_status": sme.verification_status,
        "credit_score": latest.credit_score if latest else None,
        "risk_band": latest.risk_band if latest else None,
        "risk_label": latest.risk_label if latest else None,
        "recommendation": latest.recommendation if latest else None,
        "assessments": len(assessments),
        "open_applications": sum(1 for a in apps if a.status in ("submitted", "under_review", "info_requested")),
        "approved_applications": sum(1 for a in apps if a.status == "approved"),
        "active_projects": sum(1 for p in projects if p.status in ("active", "at_risk", "planned")),
        "open_alerts": len(open_alerts),
        "outstanding_repayments": round(outstanding, 2),
        "next_repayment": next_repayment,
        "avg_monthly_revenue": cf["avg_monthly_revenue"],
        "liquidity_buffer_months": cf["liquidity_buffer_months"],
        "months_of_financials": cf["months_available"],
    }
    charts = {
        "cashflow": [
            {"period": r.period, "revenue": r.revenue, "expenses": r.operating_expenses, "net": round(r.revenue - r.operating_expenses - r.loan_repayments, 2)}
            for r in sorted(sme.financials, key=lambda r: r.period)[-12:]
            if r.source == "declared" or r.source == "bank_statement"
        ],
        "assessments": [
            {"date": a.created_at.date().isoformat(), "credit_score": a.credit_score, "pd_score": round(a.pd_score * 100, 1)}
            for a in assessments[-8:]
        ],
        "applications_by_status": dict(Counter(a.status for a in apps)),
        "project_progress": [
            {
                "id": p.id,
                "title": p.title,
                "actual": assess_project_risk(p)["progress"]["actual_progress"],
                "expected": assess_project_risk(p)["progress"]["expected_progress"],
                "risk_level": p.risk_level,
                "delay_risk": round(p.delay_risk * 100, 1),
            }
            for p in projects[:6]
        ],
        "repayment_schedule": [
            {"due_date": r.due_date.isoformat(), "amount_due": r.amount_due, "amount_paid": r.amount_paid, "status": r.status, "project": p.title}
            for p in projects
            for r in p.repayments
        ][:18],
    }
    return {
        "role": user.role,
        "kpis": kpis,
        "portfolio": {
            "credit_limit": sum(a.final_amount or a.requested_amount for a in assessments if a.review_decision == "approved"),
            "requested": sum(a.amount_requested for a in apps if a.status in ("submitted", "under_review", "info_requested", "approved")),
        },
        "charts": charts,
        "recent_alerts": [alert_to_dict(a) for a in alerts],
        "pipeline": dict(Counter(a.status for a in apps)),
    }


def _staff_dashboard(user: User, db: Session) -> dict:
    smes = db.scalars(select(SME)).all()
    apps = db.scalars(select(Application)).all()
    projects = db.scalars(select(Project)).all()
    assessments = db.scalars(select(CreditAssessment).order_by(CreditAssessment.created_at)).all()
    alerts = db.scalars(select(Alert).order_by(Alert.created_at.desc())).all()
    opps = db.scalars(select(FundingOpportunity)).all()

    if user.role == "fi_partner":
        org = user.organization or user.full_name
        apps = [a for a in apps if a.opportunity.provider in (org, user.full_name)]
        my_sme_ids = {a.sme_id for a in apps}
        smes = [s for s in smes if s.id in my_sme_ids]
        projects = [p for p in projects if p.sme_id in my_sme_ids]
        assessments = [a for a in assessments if a.sme_id in my_sme_ids]
        alerts = [a for a in alerts if a.sme_id in my_sme_ids]

    latest_by_sme: dict[int, CreditAssessment] = {}
    for a in assessments:
        latest_by_sme[a.sme_id] = a

    decided = [a for a in apps if a.decision_at and a.submitted_at]
    decision_days = [max(0.0, (a.decision_at - a.submitted_at).total_seconds() / 86400.0) for a in decided]
    open_alerts = [a for a in alerts if a.status in ("open", "acknowledged")]
    active_projects = [p for p in projects if p.status in ("active", "at_risk", "planned")]

    kpis = {
        "total_smes": len(smes),
        "verified_smes": sum(1 for s in smes if s.verification_status == "verified"),
        "pending_verifications": sum(1 for s in smes if s.verification_status == "pending"),
        "assessed_smes": len(latest_by_sme),
        "women_owned": sum(1 for s in smes if s.women_owned),
        "youth_owned": sum(1 for s in smes if s.youth_owned),
        "applications_total": len(apps),
        "applications_open": sum(1 for a in apps if a.status in ("submitted", "under_review", "info_requested")),
        "approvals": sum(1 for a in apps if a.status == "approved"),
        "declines": sum(1 for a in apps if a.status == "declined"),
        "approval_rate": round(100 * sum(1 for a in apps if a.status == "approved") / max(1, sum(1 for a in apps if a.status in ("approved", "declined"))), 1),
        "approved_value": round(sum(a.amount_requested for a in apps if a.status == "approved"), 2),
        "projects_total": len(projects),
        "projects_active": len(active_projects),
        "projects_at_risk": sum(1 for p in projects if p.status == "at_risk"),
        "projects_high_risk": sum(1 for p in projects if p.risk_level == "high" and p.status != "completed"),
        "open_alerts": len(open_alerts),
        "high_severity_alerts": sum(1 for a in open_alerts if a.severity in ("high", "critical")),
        "portfolio_approved_value": round(sum(p.approved_budget for p in projects), 2),
        "portfolio_disbursed": round(sum(p.disbursed_amount for p in projects), 2),
        "median_decision_days": round(float(median(decision_days)), 2) if decision_days else None,
        "avg_model_pd": round(100 * sum(a.pd_score for a in latest_by_sme.values()) / max(1, len(latest_by_sme)), 1) if latest_by_sme else None,
        "outstanding_repayments": round(sum(r.amount_due - r.amount_paid for p in projects for r in p.repayments if r.amount_paid < r.amount_due), 2),
        "overdue_repayments": sum(1 for p in projects for r in p.repayments if r.status in ("late", "missed") and r.amount_paid < r.amount_due),
    }

    # Charts
    band_counts = Counter(a.risk_band for a in latest_by_sme.values())
    sector_rows = []
    for s in SECTORS_ORDER:
        sector_smes = [x for x in smes if x.sector == s]
        if not sector_smes:
            continue
        ids = {x.id for x in sector_smes}
        sector_apps = [a for a in apps if a.sme_id in ids]
        sector_rows.append(
            {
                "name": s.replace(" & ", " & "),
                "short": s.split(" & ")[0].split(" ")[0],
                "smes": len(sector_smes),
                "applications": len(sector_apps),
                "approved_value": round(sum(a.amount_requested for a in sector_apps if a.status == "approved"), 2),
                "avg_score": round(sum(latest_by_sme[x.id].credit_score for x in sector_smes if x.id in latest_by_sme) / max(1, sum(1 for x in sector_smes if x.id in latest_by_sme))) if any(x.id in latest_by_sme for x in sector_smes) else None,
            }
        )
    region_rows = [{"name": k, "smes": v} for k, v in Counter(s.region for s in smes).most_common()]
    alert_type_rows = [{"name": k.replace("_", " "), "count": v} for k, v in Counter(a.alert_type for a in open_alerts).most_common()]

    # Monthly applications (last 6 months)
    today = date.today()
    months = []
    for i in range(5, -1, -1):
        y = today.year
        m = today.month - i
        while m <= 0:
            m += 12
            y -= 1
        label = f"{y}-{m:02d}"
        month_apps = [a for a in apps if (a.submitted_at or a.created_at).strftime("%Y-%m") == label]
        months.append({"month": label, "submitted": len(month_apps), "approved": sum(1 for a in month_apps if a.status == "approved")})

    funnel = [
        {"stage": "Registered businesses", "count": len(smes)},
        {"stage": "With 3+ months of records", "count": sum(1 for s in smes if len(s.financials) >= 3)},
        {"stage": "Credit assessed", "count": len(latest_by_sme)},
        {"stage": "Applied for financing", "count": len({a.sme_id for a in apps})},
        {"stage": "Approved", "count": len({a.sme_id for a in apps if a.status == "approved"})},
        {"stage": "Project under monitoring", "count": len({p.sme_id for p in projects})},
    ]
    top_opps = sorted(
        [{"title": o.title, "provider": o.provider, "applications": sum(1 for a in apps if a.opportunity_id == o.id)} for o in opps],
        key=lambda d: d["applications"],
        reverse=True,
    )[:5]

    charts = {
        "applications_by_status": dict(Counter(a.status for a in apps)),
        "projects_by_risk": {
            "Low": sum(1 for p in projects if p.risk_level == "low" and p.status != "completed"),
            "Medium": sum(1 for p in projects if p.risk_level == "medium" and p.status != "completed"),
            "High": sum(1 for p in projects if p.risk_level == "high" and p.status != "completed"),
        },
        "credit_bands": {b: band_counts.get(b, 0) for b in ["A", "B", "C", "D", "E"]},
        "sectors": sector_rows,
        "regions": region_rows,
        "funnel": funnel,
        "monthly_applications": months,
        "top_opportunities": top_opps,
        "alert_types": alert_type_rows,
    }
    return {
        "role": user.role,
        "kpis": kpis,
        "portfolio": {"approved_value": kpis["approved_value"], "disbursed": kpis["portfolio_disbursed"], "outstanding": kpis["outstanding_repayments"]},
        "charts": charts,
        "recent_alerts": [alert_to_dict(a) for a in open_alerts[:6]],
        "pipeline": dict(Counter(a.status for a in apps)),
    }
