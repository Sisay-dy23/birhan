from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CREDIT_ROLES, STAFF_ROLES, get_current_user, get_visible_sme
from app.ml.inference import match_sme_to_opportunity, run_credit_assessment
from app.models import Application, ApplicationEvent, CreditAssessment, FundingOpportunity, SME, User
from app.schemas import ApplicationCreate, ApplicationDecision, ApplicationOut
from app.services import audit, serialize_application

router = APIRouter(tags=["applications"])

DECIDERS = CREDIT_ROLES | {"fi_partner"}


def _months_operating(sme: SME) -> float:
    today = date.today()
    return max(0.0, (today.year + today.month / 12.0) - sme.established_year) * 12.0


def _can_view(user: User, app_row: Application) -> bool:
    if user.role == "sme":
        return app_row.sme.user_id == user.id
    if user.role == "fi_partner":
        return app_row.opportunity.provider == (user.organization or user.full_name) or app_row.opportunity.provider == user.full_name
    return user.role in STAFF_ROLES


def _get_app(app_id: int, db: Session, user: User) -> Application:
    app_row = db.get(Application, app_id)
    if app_row is None or not _can_view(user, app_row):
        # Hide existence from unauthorised users.
        raise HTTPException(status_code=404, detail="Application not found")
    return app_row


def _add_event(db: Session, app_row: Application, actor: User, from_status: str | None, to_status: str, note: str | None = None) -> None:
    db.add(ApplicationEvent(application_id=app_row.id, actor_id=actor.id, from_status=from_status, to_status=to_status, note=note))


@router.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(payload: ApplicationCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "sme":
        raise HTTPException(status_code=403, detail="Financing applications are submitted by the business owner.")
    sme = db.scalar(select(SME).where(SME.user_id == user.id).order_by(SME.created_at))
    if sme is None:
        raise HTTPException(status_code=400, detail="Create your business profile before applying.")
    if sme.verification_status == "rejected":
        raise HTTPException(status_code=400, detail="Your business verification was rejected. Resolve the issues noted before applying.")
    opp = db.get(FundingOpportunity, payload.opportunity_id)
    if opp is None or not opp.is_active:
        raise HTTPException(status_code=404, detail="Funding opportunity is not available.")
    if payload.amount_requested < opp.min_amount or payload.amount_requested > opp.max_amount:
        raise HTTPException(status_code=400, detail=f"Requested amount must be between ETB {opp.min_amount:,.0f} and ETB {opp.max_amount:,.0f} for this opportunity.")
    if payload.tenor_months < opp.min_tenor or payload.tenor_months > opp.max_tenor:
        raise HTTPException(status_code=400, detail=f"Tenor must be between {opp.min_tenor} and {opp.max_tenor} months for this opportunity.")
    if sme.consent_given_at is None:
        raise HTTPException(status_code=400, detail="Consent to data processing is required before applying.")

    match = match_sme_to_opportunity(sme, opp, _months_operating(sme))
    if not match["eligible"]:
        raise HTTPException(status_code=400, detail="Not eligible yet: " + "; ".join(match["gaps"]))
    # Duplicate open application guard
    dup = db.scalar(
        select(Application).where(
            Application.sme_id == sme.id,
            Application.opportunity_id == opp.id,
            Application.status.in_(("submitted", "under_review", "info_requested", "approved")),
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"You already have an active application ({dup.ref}) for this opportunity.")

    assessment_id = None
    if payload.run_assessment:
        if len(sme.financials) < 3:
            raise HTTPException(status_code=400, detail="Add at least 3 months of cash-flow records before applying, or disable the assessment option.")
        rate = opp.indicative_rate if opp.indicative_rate is not None else 14.0
        result = run_credit_assessment(sme, payload.amount_requested, payload.tenor_months, payload.purpose, rate)
        assessment = CreditAssessment(
            sme_id=sme.id,
            requested_amount=payload.amount_requested,
            tenor_months=payload.tenor_months,
            purpose=payload.purpose,
            status="pending_review",
            pd_score=result["pd_score"],
            credit_score=result["credit_score"],
            risk_band=result["risk_band"],
            risk_label=result["risk_label"],
            recommendation=result["recommendation"],
            model_version=result["model_version"],
            metrics_snapshot={**result["metrics_snapshot"], "all_factors": result["all_factors"]},
            factors=result["factors"],
            risk_flags=result["risk_flags"],
            data_quality=result["data_quality"],
            affordability=result["affordability"],
            cashflow_summary=result["cashflow_summary"],
            narrative=result["narrative"],
            created_by=user.id,
        )
        db.add(assessment)
        db.flush()
        assessment_id = assessment.id
        audit(db, user, "credit.assessed", "credit_assessment", assessment.id, {"sme_id": sme.id, "pd": result["pd_score"], "via": "application"})

    app_row = Application(
        ref="PENDING",
        sme_id=sme.id,
        opportunity_id=opp.id,
        amount_requested=payload.amount_requested,
        tenor_months=payload.tenor_months,
        purpose=payload.purpose.strip(),
        status="submitted",
        assessment_id=assessment_id,
        match_score=match["score"],
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(app_row)
    db.flush()
    app_row.ref = f"BRH-{datetime.now(timezone.utc).year}-{app_row.id:04d}"
    _add_event(db, app_row, user, None, "submitted", "Application submitted through the marketplace.")
    audit(db, user, "application.submitted", "application", app_row.id, {"ref": app_row.ref, "opportunity_id": opp.id, "amount": payload.amount_requested})
    db.commit()
    db.refresh(app_row)
    return serialize_application(app_row)


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Application).order_by(Application.created_at.desc())
    if user.role == "sme":
        stmt = stmt.join(SME).where(SME.user_id == user.id)
    if status:
        stmt = stmt.where(Application.status == status)
    rows = db.scalars(stmt).all()
    if user.role == "fi_partner":
        org = user.organization or user.full_name
        rows = [r for r in rows if r.opportunity.provider in (org, user.full_name)]
    return [serialize_application(r) for r in rows]


@router.get("/applications/{app_id}", response_model=ApplicationOut)
def get_application(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app_row = _get_app(app_id, db, user)
    return serialize_application(app_row)


@router.post("/applications/{app_id}/decision", response_model=ApplicationOut)
def decide_application(app_id: int, payload: ApplicationDecision, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in DECIDERS:
        raise HTTPException(status_code=403, detail="Only credit officers, partner institutions and administrators can decide applications.")
    app_row = _get_app(app_id, db, user)
    if user.role == "fi_partner":
        org = user.organization or user.full_name
        if app_row.opportunity.provider not in (org, user.full_name):
            raise HTTPException(status_code=403, detail="This application is for another institution's programme.")
    allowed = {
        "under_review": {"submitted", "info_requested"},
        "info_requested": {"submitted", "under_review"},
        "approved": {"submitted", "under_review", "info_requested"},
        "declined": {"submitted", "under_review", "info_requested"},
    }
    if payload.decision not in allowed:
        raise HTTPException(status_code=400, detail="Decision must be under_review, info_requested, approved or declined.")
    if app_row.status not in allowed[payload.decision]:
        raise HTTPException(status_code=409, detail=f"Cannot move an application from '{app_row.status}' to '{payload.decision}'.")
    if payload.decision in ("declined", "info_requested") and len(payload.note.strip()) < 5:
        raise HTTPException(status_code=400, detail="A reason is required for this decision.")
    prev = app_row.status
    app_row.status = payload.decision
    if payload.decision in ("approved", "declined"):
        app_row.decision_at = datetime.now(timezone.utc)
        app_row.decision_note = payload.note.strip()
    if payload.decision == "under_review" and app_row.assigned_officer_id is None:
        app_row.assigned_officer_id = user.id
    _add_event(db, app_row, user, prev, payload.decision, payload.note.strip())
    audit(db, user, f"application.{payload.decision}", "application", app_row.id, {"ref": app_row.ref, "from": prev, "note": payload.note[:500]})
    db.commit()
    db.refresh(app_row)
    return serialize_application(app_row)


@router.post("/applications/{app_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app_row = _get_app(app_id, db, user)
    if user.role != "sme" or app_row.sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can withdraw an application.")
    if app_row.status not in ("submitted", "under_review", "info_requested"):
        raise HTTPException(status_code=409, detail=f"An application that is '{app_row.status}' cannot be withdrawn.")
    prev = app_row.status
    app_row.status = "withdrawn"
    _add_event(db, app_row, user, prev, "withdrawn", "Withdrawn by the applicant.")
    audit(db, user, "application.withdrawn", "application", app_row.id, {"ref": app_row.ref})
    db.commit()
    db.refresh(app_row)
    return serialize_application(app_row)


@router.post("/applications/{app_id}/resubmit", response_model=ApplicationOut)
def resubmit_application(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app_row = _get_app(app_id, db, user)
    if user.role != "sme" or app_row.sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can resubmit.")
    if app_row.status != "info_requested":
        raise HTTPException(status_code=409, detail="Only applications awaiting information can be resubmitted.")
    prev = app_row.status
    app_row.status = "submitted"
    _add_event(db, app_row, user, prev, "submitted", "Additional information submitted by the applicant.")
    audit(db, user, "application.resubmitted", "application", app_row.id, {"ref": app_row.ref})
    db.commit()
    db.refresh(app_row)
    return serialize_application(app_row)
