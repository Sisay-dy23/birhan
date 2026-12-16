import hashlib
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import (
    CREDIT_ROLES,
    MONITORING_ROLES,
    STAFF_ROLES,
    get_current_user,
    require_roles,
)
from app.ml.inference import assess_project_risk, score_expense
from app.models import (
    Application,
    EvidenceFile,
    Expense,
    Milestone,
    ProgressReport,
    Project,
    Repayment,
    SME,
    User,
)
from app.schemas import (
    EvidenceOut,
    EvidenceVerify,
    ExpenseIn,
    ExpenseOut,
    MilestoneIn,
    MilestoneOut,
    MilestoneVerify,
    ProgressReportIn,
    ProgressReportOut,
    ProjectCreate,
    ProjectDetailOut,
    ProjectOut,
    RepaymentOut,
    RepaymentUpdate,
)
from app.services import alert_guidance, audit, build_repayment_schedule, refresh_project_state, upsert_alert

router = APIRouter(tags=["projects"])

UPLOAD_DIR = Path(settings.upload_dir)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}
PROJECT_MANAGERS = MONITORING_ROLES | CREDIT_ROLES
UPDATABLE_STATUSES = {"active", "planned", "at_risk", "completed", "cancelled"}


def _can_view(user: User, project: Project) -> bool:
    if user.role in STAFF_ROLES:
        return True
    return project.sme.user_id == user.id


def _get_project(db: Session, project_id: int, user: User) -> Project:
    project = db.get(Project, project_id)
    if project is None or not _can_view(user, project):
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _project_base(project: Project) -> dict:
    data = {c.name: getattr(project, c.name) for c in project.__table__.columns}
    data["sme_name"] = project.sme.business_name if project.sme else None
    return data


def _milestone_out(m: Milestone, project: Project) -> dict:
    data = {c.name: getattr(m, c.name) for c in m.__table__.columns if c.name != "project_id"}
    data["project_id"] = m.project_id
    data["actual_spend"] = round(sum(e.amount for e in project.expenses if e.milestone_id == m.id), 2)
    return data


def _evidence_out(e: EvidenceFile) -> dict:
    return {c.name: getattr(e, c.name) for c in e.__table__.columns if c.name not in ("stored_name", "uploaded_by")}


def _report_out(r: ProgressReport) -> dict:
    data = {c.name: getattr(r, c.name) for c in r.__table__.columns}
    data["submitter_name"] = None
    data["evidence"] = [_evidence_out(e) for e in sorted(r.evidence, key=lambda e: e.created_at)]
    return data


def _expense_out(e: Expense) -> dict:
    data = {c.name: getattr(e, c.name) for c in e.__table__.columns}
    return data


def _alert_out(a) -> dict:
    return {
        **alert_guidance(a.alert_type, a.metadata_json),
        "id": a.id,
        "project_id": a.project_id,
        "sme_id": a.sme_id,
        "application_id": a.application_id,
        "alert_type": a.alert_type,
        "severity": a.severity,
        "title": a.title,
        "message": a.message,
        "status": a.status,
        "assigned_to": a.assigned_to,
        "acknowledged_at": a.acknowledged_at,
        "resolved_at": a.resolved_at,
        "resolution_note": a.resolution_note,
        "metadata_json": a.metadata_json,
        "created_at": a.created_at,
        "project_title": a.project.title if a.project else None,
        "sme_name": a.project.sme.business_name if a.project and a.project.sme else None,
    }


def _project_detail(project: Project) -> dict:
    data = _project_base(project)
    data["milestones"] = [_milestone_out(m, project) for m in sorted(project.milestones, key=lambda m: m.seq)]
    data["reports"] = [_report_out(r) for r in sorted(project.reports, key=lambda r: r.created_at, reverse=True)]
    data["expenses"] = [_expense_out(e) for e in sorted(project.expenses, key=lambda e: (e.expense_date, e.id), reverse=True)]
    data["evidence"] = [_evidence_out(e) for e in sorted(project.evidence, key=lambda e: e.created_at, reverse=True)]
    data["alerts"] = [_alert_out(a) for a in sorted(project.alerts, key=lambda a: a.created_at, reverse=True)]
    data["repayments"] = [{c.name: getattr(r, c.name) for c in r.__table__.columns} for r in sorted(project.repayments, key=lambda r: r.due_date)]
    return data


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Project).order_by(Project.created_at.desc())
    if user.role not in STAFF_ROLES:
        stmt = stmt.join(SME).where(SME.user_id == user.id)
    if status:
        stmt = stmt.where(Project.status == status)
    rows = db.scalars(stmt).all()
    return [_project_base(p) for p in rows]


@router.post("/projects", response_model=ProjectDetailOut, status_code=201)
def create_project(payload: ProjectCreate, user: User = Depends(require_roles(*PROJECT_MANAGERS)), db: Session = Depends(get_db)):
    sme = db.get(SME, payload.sme_id)
    if sme is None:
        raise HTTPException(status_code=404, detail="Business not found")
    app_row: Application | None = None
    if payload.application_id is not None:
        app_row = db.get(Application, payload.application_id)
        if app_row is None or app_row.sme_id != sme.id:
            raise HTTPException(status_code=400, detail="Application does not belong to this business.")
        if app_row.status != "approved":
            raise HTTPException(status_code=409, detail="Only an approved application can be converted into a project.")
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be after start date.")
    if not payload.milestones:
        raise HTTPException(status_code=400, detail="At least one milestone is required.")
    running = payload.start_date
    for i, m in enumerate(sorted(payload.milestones, key=lambda x: x.planned_start), start=1):
        if m.planned_end < m.planned_start:
            raise HTTPException(status_code=400, detail=f"Milestone '{m.title}' ends before it starts.")
        if m.planned_start < payload.start_date - timedelta(days=1) or m.planned_end > payload.end_date + timedelta(days=1):
            raise HTTPException(status_code=400, detail=f"Milestone '{m.title}' falls outside the project period.")
        if m.planned_start < running:
            raise HTTPException(status_code=400, detail="Milestones cannot overlap or be out of sequence.")
        running = m.planned_end
    total_ms = sum(m.planned_budget for m in payload.milestones)
    if total_ms > payload.approved_budget * 1.05:
        raise HTTPException(status_code=400, detail="Milestone budgets exceed the approved project budget.")

    project = Project(
        sme_id=sme.id,
        application_id=payload.application_id,
        title=payload.title.strip(),
        description=payload.description,
        sector=sme.sector,
        region=sme.region,
        approved_budget=payload.approved_budget,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="active" if payload.start_date <= date.today() else "planned",
        monitoring_officer_id=payload.monitoring_officer_id or (user.id if user.role == "monitoring_officer" else None),
    )
    db.add(project)
    db.flush()
    for i, m in enumerate(sorted(payload.milestones, key=lambda x: x.planned_start), start=1):
        db.add(
            Milestone(
                project_id=project.id,
                seq=i,
                title=m.title.strip(),
                description=m.description,
                planned_start=m.planned_start,
                planned_end=m.planned_end,
                planned_budget=m.planned_budget,
            )
        )
    db.flush()
    tenor = 24
    rate = 14.0
    if app_row is not None:
        tenor = app_row.tenor_months
        rate = app_row.opportunity.indicative_rate if app_row.opportunity.indicative_rate is not None else 14.0
    build_repayment_schedule(db, project, payload.approved_budget, tenor, rate)
    db.flush()
    db.refresh(project)
    refresh_project_state(db, project)
    audit(db, user, "project.created", "project", project.id, {"sme_id": sme.id, "budget": payload.approved_budget, "from_application": payload.application_id})
    db.commit()
    db.refresh(project)
    return _project_detail(project)


@router.get("/projects/{project_id}", response_model=ProjectDetailOut)
def get_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    refresh_project_state(db, project)
    db.commit()
    db.refresh(project)
    data = _project_detail(project)
    data["progress"] = assess_project_risk(project)["progress"]
    data["progress"]["delay_risk"] = project.delay_risk
    data["progress"]["risk_level"] = project.risk_level
    return data


@router.get("/projects/{project_id}/risk")
def project_risk(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    refresh_project_state(db, project)
    db.commit()
    return assess_project_risk(project)


@router.post("/projects/{project_id}/milestones", response_model=MilestoneOut, status_code=201)
def add_milestone(project_id: int, payload: MilestoneIn, user: User = Depends(require_roles(*PROJECT_MANAGERS)), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    if payload.planned_end < payload.planned_start:
        raise HTTPException(status_code=400, detail="Milestone ends before it starts.")
    seq = (max([m.seq for m in project.milestones]) if project.milestones else 0) + 1
    m = Milestone(project_id=project.id, seq=seq, title=payload.title.strip(), description=payload.description, planned_start=payload.planned_start, planned_end=payload.planned_end, planned_budget=payload.planned_budget)
    db.add(m)
    db.flush()
    audit(db, user, "milestone.added", "project", project.id, {"milestone": m.title})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(m)
    return _milestone_out(m, project)


@router.patch("/projects/{project_id}/milestones/{milestone_id}/verify", response_model=MilestoneOut)
def verify_milestone(project_id: int, milestone_id: int, payload: MilestoneVerify, user: User = Depends(require_roles(*MONITORING_ROLES)), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    m = next((x for x in project.milestones if x.id == milestone_id), None)
    if m is None:
        raise HTTPException(status_code=404, detail="Milestone not found")
    if payload.decision not in ("verified", "returned"):
        raise HTTPException(status_code=400, detail="Decision must be verified or returned.")
    if payload.decision == "returned" and not (payload.note or "").strip():
        raise HTTPException(status_code=400, detail="Explain what needs to be corrected.")
    m.verification_status = payload.decision
    m.verified_by = user.id
    m.verified_at = datetime.now(timezone.utc)
    if payload.decision == "verified" and m.progress_percent >= 100:
        m.status = "completed"
        m.completed_at = m.completed_at or datetime.now(timezone.utc)
    audit(db, user, f"milestone.{payload.decision}", "project", project.id, {"milestone_id": m.id, "note": payload.note})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(m)
    return _milestone_out(m, project)


@router.post("/projects/{project_id}/reports", response_model=ProgressReportOut, status_code=201)
def submit_progress_report(project_id: int, payload: ProgressReportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    if user.role != "sme" and user.role not in MONITORING_ROLES and user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the borrower or a monitoring officer can submit progress reports.")
    if user.role == "sme" and project.sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not permitted")
    if not payload.certification:
        raise HTTPException(status_code=400, detail="You must certify that the report is accurate before submitting.")
    if project.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="This project is closed.")
    if payload.report_date > date.today() + timedelta(days=1):
        raise HTTPException(status_code=400, detail="Report date cannot be in the future.")
    milestone = None
    if payload.milestone_id is not None:
        milestone = next((m for m in project.milestones if m.id == payload.milestone_id), None)
        if milestone is None:
            raise HTTPException(status_code=404, detail="Milestone not found on this project.")
    report = ProgressReport(
        project_id=project.id,
        milestone_id=payload.milestone_id,
        submitted_by=user.id,
        report_date=payload.report_date,
        narrative=payload.narrative.strip(),
        progress_percent=payload.progress_percent,
        reported_spend=payload.reported_spend,
        latitude=payload.latitude,
        longitude=payload.longitude,
        status="submitted",
    )
    db.add(report)
    db.flush()
    if milestone is not None:
        milestone.progress_percent = max(milestone.progress_percent, payload.progress_percent)
        if milestone.progress_percent >= 100:
            milestone.status = "completed"
            milestone.completed_at = milestone.completed_at or datetime.now(timezone.utc)
        elif milestone.progress_percent > 0 and milestone.status in ("pending", "overdue"):
            milestone.status = "in_progress"
        elif milestone.status == "pending":
            milestone.status = "in_progress"
    audit(db, user, "report.submitted", "project", project.id, {"report_id": report.id, "milestone_id": payload.milestone_id, "progress": payload.progress_percent})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(report)
    return _report_out(report)


@router.post("/projects/{project_id}/reports/{report_id}/evidence", response_model=EvidenceOut, status_code=201)
async def upload_evidence(
    project_id: int,
    report_id: int,
    file: UploadFile = File(...),
    doc_type: str = Form("other"),
    captured_at: date | None = Form(None),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    milestone_id: int | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _get_project(db, project_id, user)
    if user.role == "sme" and project.sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not permitted")
    if user.role not in ("sme",) and user.role not in MONITORING_ROLES and user.role != "admin":
        raise HTTPException(status_code=403, detail="Not permitted")
    report = db.get(ProgressReport, report_id)
    if report is None or report.project_id != project.id:
        raise HTTPException(status_code=404, detail="Progress report not found")
    if doc_type not in ("receipt", "invoice", "photo", "contract", "bank_statement", "inspection", "other"):
        raise HTTPException(status_code=400, detail="Unsupported document type.")
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload a JPG, PNG, WebP, PDF or TXT file.")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File exceeds the 8 MB limit.")
    if latitude is not None and not (-90 <= latitude <= 90):
        raise HTTPException(status_code=400, detail="Latitude out of range.")
    if longitude is not None and not (-180 <= longitude <= 180):
        raise HTTPException(status_code=400, detail="Longitude out of range.")
    sha = hashlib.sha256(content).hexdigest()
    stored_name = f"{uuid.uuid4().hex}{ALLOWED_MIME[mime]}"
    (UPLOAD_DIR / stored_name).write_bytes(content)

    notes: list[str] = []
    status = "pending"
    dup = next((e for e in project.evidence if e.sha256 == sha), None)
    if dup is not None:
        status = "flagged"
        notes.append(f"Duplicate of evidence #{dup.id} ({dup.original_name}); the same file cannot support two submissions.")
    if captured_at is not None and captured_at > report.report_date + timedelta(days=1):
        status = "flagged"
        notes.append("Capture date is after the report date.")
    if doc_type == "photo" and (latitude is None or longitude is None):
        notes.append("No GPS coordinates supplied for this photo; field staff should confirm location.")
        if status == "pending":
            status = "flagged"
    evidence = EvidenceFile(
        project_id=project.id,
        milestone_id=milestone_id if milestone_id is not None else report.milestone_id,
        report_id=report.id,
        uploaded_by=user.id,
        stored_name=stored_name,
        original_name=file.filename or f"evidence{ALLOWED_MIME[mime]}",
        mime=mime,
        size=len(content),
        doc_type=doc_type,
        captured_at=captured_at,
        latitude=latitude,
        longitude=longitude,
        sha256=sha,
        verification_status=status,
        notes="; ".join(notes) if notes else None,
    )
    db.add(evidence)
    db.flush()
    if status == "flagged":
        upsert_alert(
            db,
            dedupe_key=f"evidence_flag:{evidence.id}",
            alert_type="evidence_flag",
            severity="medium",
            title=f"{project.title}: evidence flagged",
            message=f"Uploaded {doc_type} '{evidence.original_name}' was flagged automatically: {'; '.join(notes)}",
            project_id=project.id,
            sme_id=project.sme_id,
            assigned_to=project.monitoring_officer_id,
            metadata={"evidence_id": evidence.id},
        )
    audit(db, user, "evidence.uploaded", "project", project.id, {"evidence_id": evidence.id, "doc_type": doc_type, "size": len(content), "status": status, "sha256": sha[:16]})
    db.commit()
    db.refresh(evidence)
    return _evidence_out(evidence)


@router.get("/evidence/{evidence_id}/file")
def get_evidence_file(evidence_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    evidence = db.get(EvidenceFile, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    project = evidence.project
    if not _can_view(user, project):
        raise HTTPException(status_code=404, detail="Evidence not found")
    path = UPLOAD_DIR / evidence.stored_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="File is no longer available on disk")
    audit(db, user, "evidence.viewed", "project", project.id, {"evidence_id": evidence.id})
    db.commit()
    return FileResponse(path, media_type=evidence.mime, filename=evidence.original_name)


@router.patch("/evidence/{evidence_id}/verify", response_model=EvidenceOut)
def verify_evidence(evidence_id: int, payload: EvidenceVerify, user: User = Depends(require_roles(*MONITORING_ROLES)), db: Session = Depends(get_db)):
    evidence = db.get(EvidenceFile, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if payload.decision not in ("verified", "flagged"):
        raise HTTPException(status_code=400, detail="Decision must be verified or flagged.")
    evidence.verification_status = payload.decision
    if payload.notes:
        evidence.notes = payload.notes
    audit(db, user, f"evidence.{payload.decision}", "project", evidence.project_id, {"evidence_id": evidence.id, "notes": payload.notes})
    refresh_project_state(db, evidence.project)
    db.commit()
    db.refresh(evidence)
    return _evidence_out(evidence)


@router.post("/projects/{project_id}/expenses", response_model=ExpenseOut, status_code=201)
def record_expense(project_id: int, payload: ExpenseIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    if user.role == "sme" and project.sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not permitted")
    if user.role not in PROJECT_MANAGERS and user.role != "sme" and user.role != "admin":
        raise HTTPException(status_code=403, detail="Not permitted")
    if project.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="This project is closed.")
    if payload.milestone_id is not None and not any(m.id == payload.milestone_id for m in project.milestones):
        raise HTTPException(status_code=404, detail="Milestone not found on this project.")
    scored = score_expense(
        project,
        amount=payload.amount,
        category=payload.category,
        vendor=payload.vendor,
        expense_date=payload.expense_date,
        invoice_number=payload.invoice_number,
        milestone_id=payload.milestone_id,
    )
    expense = Expense(
        project_id=project.id,
        milestone_id=payload.milestone_id,
        category=payload.category.strip(),
        vendor=payload.vendor.strip(),
        description=payload.description,
        amount=payload.amount,
        expense_date=payload.expense_date,
        payment_method=payload.payment_method,
        invoice_number=payload.invoice_number,
        recorded_by=user.id,
        anomaly_score=scored["anomaly_score"],
        anomaly_flags=scored["flags"],
    )
    db.add(expense)
    db.flush()
    if scored["flags"]:
        top = scored["flags"][0]
        upsert_alert(
            db,
            dedupe_key=f"expense:{expense.id}",
            alert_type="expense_anomaly",
            severity="high" if top["severity"] == "high" else "medium",
            title=f"{project.title}: expense flagged ({top['code'].replace('_', ' ')})",
            message=f"ETB {expense.amount:,.0f} to {expense.vendor} ({expense.category}): " + " ".join(f["message"] for f in scored["flags"]),
            project_id=project.id,
            sme_id=project.sme_id,
            assigned_to=project.monitoring_officer_id,
            metadata={"expense_id": expense.id, "flags": scored["flags"], "anomaly_score": scored["anomaly_score"]},
        )
    audit(db, user, "expense.recorded", "project", project.id, {"expense_id": expense.id, "amount": expense.amount, "flags": [f["code"] for f in scored["flags"]]})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(expense)
    return _expense_out(expense)


@router.patch("/projects/{project_id}/repayments/{repayment_id}", response_model=RepaymentOut)
def update_repayment(project_id: int, repayment_id: int, payload: RepaymentUpdate, user: User = Depends(require_roles(*PROJECT_MANAGERS)), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    r = next((x for x in project.repayments if x.id == repayment_id), None)
    if r is None:
        raise HTTPException(status_code=404, detail="Instalment not found")
    r.amount_paid = payload.amount_paid
    if payload.amount_paid >= r.amount_due:
        r.status = "paid"
        r.paid_date = payload.paid_date or date.today()
    else:
        r.paid_date = payload.paid_date
        r.status = "late" if r.due_date < date.today() else "scheduled"
    audit(db, user, "repayment.recorded", "project", project.id, {"repayment_id": r.id, "amount_paid": payload.amount_paid, "status": r.status})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(r)
    return r


@router.patch("/projects/{project_id}/status", response_model=ProjectOut)
def update_project_status(project_id: int, payload: dict, user: User = Depends(require_roles(*PROJECT_MANAGERS)), db: Session = Depends(get_db)):
    project = _get_project(db, project_id, user)
    status = payload.get("status")
    if status not in UPDATABLE_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid project status.")
    if status == "completed":
        incomplete = [m.title for m in project.milestones if m.progress_percent < 100]
        if incomplete:
            raise HTTPException(status_code=409, detail=f"Cannot complete the project: milestones still open ({', '.join(incomplete[:3])}).")
        if project.repayments and any(r.status != "paid" and r.amount_paid < r.amount_due for r in project.repayments):
            # Allow completion with outstanding repayments only if forced by admin
            if user.role != "admin":
                raise HTTPException(status_code=409, detail="Outstanding repayments remain. Only an administrator can close the project with a balance.")
    project.status = status
    if "disbursed_amount" in payload and payload["disbursed_amount"] is not None:
        if float(payload["disbursed_amount"]) < 0:
            raise HTTPException(status_code=400, detail="Disbursed amount cannot be negative.")
        project.disbursed_amount = float(payload["disbursed_amount"])
    if "monitoring_officer_id" in payload and payload["monitoring_officer_id"] is not None:
        officer = db.get(User, int(payload["monitoring_officer_id"]))
        if officer is None or officer.role not in ("monitoring_officer", "admin"):
            raise HTTPException(status_code=400, detail="Assign a monitoring officer or administrator.")
        project.monitoring_officer_id = officer.id
    audit(db, user, "project.updated", "project", project.id, {"status": status, "disbursed_amount": project.disbursed_amount})
    refresh_project_state(db, project)
    db.commit()
    db.refresh(project)
    data = _project_base(project)
    return data
