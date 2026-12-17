from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.inference import annuity_installment, assess_project_risk, project_features
from app.models import Alert, Application, AuditLog, ConsentGrant, DataAccessLog, Institution, Project, Repayment, User

OPEN_ALERT_STATES = ("open", "acknowledged")


def audit(db: Session, user: User | None, action: str, entity_type: str, entity_id: object | None = None, detail: dict | None = None, actor_id: int | None = None, actor_role: str | None = None) -> None:
    db.add(
        AuditLog(
            actor_id=user.id if user else actor_id,
            actor_role=user.role if user else actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            detail=detail or {},
        )
    )


def record_core_consents(db: Session, sme, user: User | None) -> list[ConsentGrant]:
    """Create the required core processing consents when a business is registered."""
    from app.privacy_policy import PURPOSE_MAP, STATEMENT_VERSION

    existing = {
        g.purpose
        for g in db.scalars(select(ConsentGrant).where(ConsentGrant.sme_id == sme.id)).all()
    }
    created: list[ConsentGrant] = []
    for purpose_key in ("credit_assessment", "project_monitoring"):
        if purpose_key in existing:
            continue
        purpose = PURPOSE_MAP[purpose_key]
        grant = ConsentGrant(
            sme_id=sme.id,
            purpose=purpose_key,
            categories=list(purpose["categories"]),
            status="granted",
            is_optional=False,
            statement_version=STATEMENT_VERSION,
            granted_by_id=user.id if user else None,
            granted_at=sme.consent_given_at or datetime.now(timezone.utc),
        )
        db.add(grant)
        created.append(grant)
    db.flush()
    return created


def resolve_institution(db: Session, user: User | None) -> Institution | None:
    """Find the financing institution a staff/partner user belongs to."""
    if user is None or not user.organization:
        return None
    if getattr(user, "institution_id", None):
        inst = db.get(Institution, user.institution_id)
        if inst is not None:
            return inst
    org = user.organization.strip()
    inst = db.scalar(select(Institution).where(Institution.name == org))
    if inst is not None:
        return inst
    for candidate in db.scalars(select(Institution)).all():
        if org and (org in candidate.name or candidate.name in org):
            return candidate
    return None


def log_data_access(
    db: Session,
    user: User | None,
    sme_id: int,
    action: str,
    *,
    resource_type: str | None = None,
    resource_id: object | None = None,
    purpose: str | None = None,
    institution: Institution | None = None,
    detail: dict | None = None,
) -> DataAccessLog:
    """Append an access / sharing / download event to the data-access audit trail."""
    inst = institution
    if inst is None and user is not None and user.role in ("fi_partner", "credit_officer", "monitoring_officer"):
        inst = resolve_institution(db, user)
    row = DataAccessLog(
        sme_id=sme_id,
        actor_id=user.id if user else None,
        actor_name=user.full_name if user else "System",
        actor_role=user.role if user else "system",
        actor_organization=user.organization if user else None,
        institution_id=inst.id if inst else None,
        institution_name=inst.name if inst else (user.organization if user else None),
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        purpose=purpose,
        detail=detail or {},
    )
    db.add(row)
    db.flush()
    return row


def upsert_alert(
    db: Session,
    *,
    dedupe_key: str,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    project_id: int | None = None,
    sme_id: int | None = None,
    application_id: int | None = None,
    assigned_to: int | None = None,
    metadata: dict | None = None,
) -> Alert:
    existing = db.scalar(
        select(Alert).where(Alert.dedupe_key == dedupe_key, Alert.status.in_(OPEN_ALERT_STATES))
    )
    if existing:
        existing.severity = severity
        existing.title = title
        existing.message = message
        if metadata is not None:
            existing.metadata_json = metadata
        return existing
    alert = Alert(
        dedupe_key=dedupe_key,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        project_id=project_id,
        sme_id=sme_id,
        application_id=application_id,
        assigned_to=assigned_to,
        metadata_json=metadata or {},
    )
    db.add(alert)
    db.flush()
    return alert


def auto_resolve_alert(db: Session, dedupe_key: str, note: str = "Condition cleared on re-evaluation.") -> None:
    existing = db.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key, Alert.status.in_(OPEN_ALERT_STATES)))
    if existing:
        existing.status = "resolved"
        existing.resolved_at = datetime.now(timezone.utc)
        existing.resolution_note = note


def _upsert_or_resolve(db: Session, condition: bool, **kwargs) -> None:
    if condition:
        upsert_alert(db, **kwargs)
    else:
        auto_resolve_alert(db, kwargs["dedupe_key"])


def refresh_project_state(db: Session, project: Project, notify: bool = True) -> dict:
    """Recompute delay risk from live monitoring data and maintain early-warning alerts."""
    risk = assess_project_risk(project)
    project.delay_risk = risk["delay_risk"]
    project.risk_level = risk["risk_level"]
    project.risk_factors = risk["risk_factors"]
    p = risk["progress"]
    gap = p["expected_progress"] - p["actual_progress"]
    active = project.status in ("active", "planned", "at_risk")
    officer = project.monitoring_officer_id

    # 1. Schedule slippage
    delay_cond = active and p["elapsed_ratio"] > 0.08 and gap > 15
    _upsert_or_resolve(
        db,
        delay_cond,
        dedupe_key=f"delay:{project.id}",
        alert_type="project_delay",
        severity="high" if (gap > 30 or risk["delay_risk"] >= 0.6) else "medium",
        title=f"{project.title}: {gap:.0f} points behind schedule",
        message=(
            f"Reported progress is {p['actual_progress']:.0f}% against {p['expected_progress']:.0f}% expected at this stage "
            f"({p['elapsed_ratio'] * 100:.0f}% of the timeline elapsed). Model delay risk: {risk['delay_risk'] * 100:.0f}%. "
            f"Consider a field verification visit and a revised milestone plan."
        ),
        project_id=project.id,
        sme_id=project.sme_id,
        assigned_to=officer,
        metadata={"progress_gap": round(gap, 1), "delay_risk": risk["delay_risk"]},
    )

    # 2. Overdue milestones
    overdue_cond = active and p["overdue_milestones"] > 0
    _upsert_or_resolve(
        db,
        overdue_cond,
        dedupe_key=f"milestone_overdue:{project.id}",
        alert_type="milestone_overdue",
        severity="high" if p["overdue_milestones"] > 1 else "medium",
        title=f"{project.title}: {p['overdue_milestones']} milestone(s) overdue",
        message=f"{p['overdue_milestones']} milestone(s) have passed their planned end date without completion.",
        project_id=project.id,
        sme_id=project.sme_id,
        assigned_to=officer,
        metadata={"overdue": p["overdue_milestones"]},
    )

    # 3. Budget vs progress
    budget_cond = active and p["spend_pct"] > 5 and (p["spend_pct"] - p["actual_progress"]) > 20
    _upsert_or_resolve(
        db,
        budget_cond,
        dedupe_key=f"budget_gap:{project.id}",
        alert_type="budget_overrun",
        severity="high" if (p["spend_pct"] - p["actual_progress"]) > 35 else "medium",
        title=f"{project.title}: spending ahead of delivery",
        message=(
            f"{p['spend_pct']:.0f}% of the approved budget is recorded as spent while reported progress is {p['actual_progress']:.0f}%. "
            f"Verify receipts and whether costs are eligible before the next disbursement."
        ),
        project_id=project.id,
        sme_id=project.sme_id,
        assigned_to=officer,
        metadata={"spend_pct": p["spend_pct"], "actual_progress": p["actual_progress"]},
    )

    # 4. Reporting / evidence gaps
    report_cond = active and p["elapsed_ratio"] > 0.1 and (p["report_ratio"] < 0.5 or p["evidence_gap_ratio"] > 0.5)
    _upsert_or_resolve(
        db,
        report_cond,
        dedupe_key=f"evidence_gap:{project.id}",
        alert_type="evidence_gap",
        severity="medium",
        title=f"{project.title}: monitoring evidence incomplete",
        message=(
            f"Only {int(p['report_ratio'] * 100)}% of expected progress reports are on file and "
            f"{int(p['evidence_gap_ratio'] * 100)}% of active milestones have no supporting evidence."
        ),
        project_id=project.id,
        sme_id=project.sme_id,
        assigned_to=officer,
        metadata={"report_ratio": p["report_ratio"], "evidence_gap_ratio": p["evidence_gap_ratio"]},
    )

    # 5. Overdue repayments
    today = date.today()
    for r in project.repayments:
        if r.status == "scheduled" and r.due_date < today:
            r.status = "missed" if r.due_date < today.replace(day=1) else "late"
        if r.status in ("late", "missed") and r.amount_paid < r.amount_due:
            upsert_alert(
                db,
                dedupe_key=f"repayment:{project.id}:{r.id}",
                alert_type="repayment",
                severity="high",
                title=f"{project.title}: repayment {r.status}",
                message=f"Instalment of ETB {r.amount_due:,.0f} due {r.due_date.isoformat()} is not fully paid.",
                project_id=project.id,
                sme_id=project.sme_id,
                assigned_to=officer,
                metadata={"repayment_id": r.id, "due_date": r.due_date.isoformat()},
            )
        elif r.status in ("paid", "late", "missed") and r.amount_paid >= r.amount_due:
            auto_resolve_alert(db, f"repayment:{project.id}:{r.id}", "Repayment recorded as paid.")

    # 6. Status hint
    if project.status in ("active", "planned") and risk["delay_risk"] >= 0.6:
        project.status = "at_risk"
    elif project.status == "at_risk" and risk["delay_risk"] < 0.4:
        project.status = "active"

    if not notify:
        db.flush()
    return risk


def build_repayment_schedule(db: Session, project: Project, principal: float | None = None, tenor_months: int | None = None, annual_rate: float = 14.0) -> list[Repayment]:
    principal = principal if principal is not None else project.approved_budget
    tenor = tenor_months or 24
    monthly = annuity_installment(principal, annual_rate, tenor)
    schedule: list[Repayment] = []
    # Start one month after the project start date.
    y, m = project.start_date.year, project.start_date.month
    for i in range(1, tenor + 1):
        m2 = m - 1 + i
        yy = y + m2 // 12
        mm = m2 % 12 + 1
        dd = min(project.start_date.day, 28)
        r = Repayment(project_id=project.id, due_date=date(yy, mm, dd), amount_due=round(monthly, 2), status="scheduled")
        db.add(r)
        schedule.append(r)
    db.flush()
    return schedule


def alert_guidance(alert_type: str, metadata: dict | None) -> dict:
    """Plain-language structure for every alert: what, why, evidence, impact, next step."""
    m = metadata or {}
    g = {
        "what_detected": "",
        "why_flagged": "",
        "supporting_evidence": [],
        "potential_impact": "",
        "recommended_action": "",
        "not_confirmed_fraud": True,
    }
    if alert_type == "project_delay":
        gap = m.get("progress_gap")
        risk = m.get("delay_risk")
        g.update(
            what_detected="Reported project progress is behind the planned schedule.",
            why_flagged="Actual milestone-weighted progress lags the time-elapsed expectation beyond the 15-point tolerance.",
            supporting_evidence=[f"Progress gap: {gap} point(s)" if gap is not None else "Progress gap recorded", f"Model delay risk: {round((risk or 0) * 100)}%" if risk is not None else "Delay-risk model score stored"],
            potential_impact="Continued slippage may delay project completion, disbursement tranches and repayment capacity.",
            recommended_action="Schedule a field verification visit, confirm constraints with the borrower and agree a revised milestone plan.",
        )
    elif alert_type == "milestone_overdue":
        g.update(
            what_detected="One or more milestones passed their planned end date without completion.",
            why_flagged="Milestone planned_end is earlier than today and progress is below 100%.",
            supporting_evidence=[f"Overdue milestones: {m.get('overdue', 'see project detail')}"],
            potential_impact="Delayed outputs can hold up the next disbursement and weaken project viability.",
            recommended_action="Contact the borrower for a recovery plan and verify whether the milestone needs formal re-planning.",
        )
    elif alert_type == "budget_overrun":
        g.update(
            what_detected="Recorded spending is running ahead of reported delivery.",
            why_flagged="Budget spent exceeds reported progress by more than 20 percentage points.",
            supporting_evidence=[f"Budget spent: {m.get('spend_pct', '—')}%", f"Reported progress: {m.get('actual_progress', '—')}%"],
            potential_impact="Funds may be used for ineligible or unverified costs, raising the risk of loss.",
            recommended_action="Request receipts and supporting evidence before the next disbursement; compare with independent price benchmarks.",
        )
    elif alert_type == "evidence_gap":
        g.update(
            what_detected="Monitoring reports or supporting evidence are incomplete.",
            why_flagged="Fewer than half of expected progress reports are on file, or active milestones lack supporting evidence.",
            supporting_evidence=[f"Reports on file: {int((m.get('report_ratio') or 0) * 100)}%", f"Active milestones without evidence: {int((m.get('evidence_gap_ratio') or 0) * 100)}%"],
            potential_impact="The bank cannot independently confirm progress, weakening accountability and early-warning coverage.",
            recommended_action="Remind the borrower to submit the outstanding progress report and attach receipts or photos.",
        )
    elif alert_type == "repayment":
        g.update(
            what_detected="A scheduled loan instalment is not fully paid.",
            why_flagged="The instalment due date has passed and amount paid is below amount due (or the payment is partial).",
            supporting_evidence=[f"Repayment reference: #{m.get('repayment_id', '—')}", f"Due date: {m.get('due_date', '—')}"],
            potential_impact="Overdue repayments affect the borrower's credit standing and the institution's portfolio quality.",
            recommended_action="Contact the borrower to establish why the instalment is unpaid and agree a catch-up or restructuring plan if needed.",
        )
    elif alert_type == "expense_anomaly":
        flags = m.get("flags") or []
        g.update(
            what_detected="A recorded expense matched one or more anomaly rules.",
            why_flagged="Automated checks flagged the expense shape (duplicate invoice, over-budget, outlier amount or unusual statistical pattern).",
            supporting_evidence=[f.get("message", "Flag recorded") if isinstance(f, dict) else str(f) for f in flags][:5] or ["Anomaly score stored on the expense record"],
            potential_impact="The expense may be duplicated, ineligible or mispriced; this is a screening signal, not proof of fraud.",
            recommended_action="Ask for the original invoice and receipt, verify the vendor and approve or reject the cost before reimbursement.",
        )
    elif alert_type == "evidence_flag":
        g.update(
            what_detected="An uploaded evidence file was flagged by automatic checks.",
            why_flagged="Checks flagged a duplicate file hash, a capture date after the report date, or a photo without GPS coordinates.",
            supporting_evidence=["File hash and upload metadata are stored with the evidence record."],
            potential_impact="Weak or duplicated evidence reduces confidence in reported progress and could support an overstated claim.",
            recommended_action="Inspect the file, request a replacement if needed, and record a verification decision with a note.",
        )
    elif alert_type == "human_review_request":
        g.update(
            what_detected="The applicant asked for a human to review their information or a credit assessment.",
            why_flagged="The applicant reported possible inaccuracies or requested an explanation/correction.",
            supporting_evidence=[m.get("reason") or "Reason recorded by the applicant."] + ([m["correction_note"]] if m.get("correction_note") else []),
            potential_impact="Acting on inaccurate data could lead to an unfair decision; a timely review protects both the applicant and the bank.",
            recommended_action="A credit officer should contact the applicant, check the cited information, correct records if needed and document the outcome.",
            not_confirmed_fraud=False,
        )
    else:
        g.update(
            what_detected="A monitoring rule or manual review raised this alert.",
            why_flagged="See the alert message for the rule that triggered it.",
            potential_impact="Review the linked project or business to assess whether any action is needed.",
            recommended_action="Inspect the linked record, then acknowledge and resolve or dismiss with a written note.",
            not_confirmed_fraud=False,
        )
    return g


def serialize_sme(sme, include_owner: bool = True) -> dict:
    data = {c.name: getattr(sme, c.name) for c in sme.__table__.columns if c.name not in ("verified_by", "created_by_id")}
    data["owner_name"] = sme.owner.full_name if include_owner and sme.owner else None
    data["owner_email"] = sme.owner.email if include_owner and sme.owner else None
    data["has_financials"] = len(sme.financials) > 0
    latest = sorted(sme.assessments, key=lambda a: a.created_at)[-1] if sme.assessments else None
    data["last_assessment"] = (
        {"id": latest.id, "credit_score": latest.credit_score, "pd_score": latest.pd_score, "risk_band": latest.risk_band, "risk_label": latest.risk_label, "recommendation": latest.recommendation, "created_at": latest.created_at.isoformat(), "status": latest.status}
        if latest
        else None
    )
    return data


def serialize_application(app_row: Application, include_events: bool = True) -> dict:
    data = {c.name: getattr(app_row, c.name) for c in app_row.__table__.columns}
    data["sme_name"] = app_row.sme.business_name if app_row.sme else None
    data["opportunity_title"] = app_row.opportunity.title if app_row.opportunity else None
    data["opportunity_provider"] = app_row.opportunity.provider if app_row.opportunity else None
    if include_events:
        data["events"] = [
            {
                "id": e.id,
                "from_status": e.from_status,
                "to_status": e.to_status,
                "note": e.note,
                "created_at": e.created_at,
                "actor_name": e.actor_id and None,
            }
            for e in app_row.events
        ]
    a = app_row.assessment
    data["assessment_summary"] = (
        {"id": a.id, "credit_score": a.credit_score, "pd_score": a.pd_score, "risk_band": a.risk_band, "risk_label": a.risk_label, "recommendation": a.recommendation, "review_decision": a.review_decision}
        if a
        else None
    )
    return data
