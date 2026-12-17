import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import CREDIT_ROLES, STAFF_ROLES, can_view_sme, get_current_user, get_visible_sme, require_roles
from app.ml.inference import credit_bundle, run_credit_assessment
from app.models import CreditAssessment, SME, User
from app.schemas import AssessmentOut, AssessmentRequest, ReviewRequest
from app.services import audit, log_data_access

router = APIRouter(tags=["credit"])


def _out(a: CreditAssessment, sme_name: str | None = None) -> dict:
    data = {c.name: getattr(a, c.name) for c in a.__table__.columns}
    data["sme_name"] = sme_name
    return data


def _visible_assessment(assessment_id: int, db: Session, user: User) -> CreditAssessment:
    a = db.get(CreditAssessment, assessment_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    if user.role == "sme":
        if a.sme.user_id != user.id:
            raise HTTPException(status_code=404, detail="Assessment not found")
    elif user.role not in STAFF_ROLES or not can_view_sme(user, a.sme, db):
        raise HTTPException(status_code=404, detail="Assessment not found")
    return a


@router.post("/smes/{sme_id}/assessments", response_model=AssessmentOut, status_code=201)
def create_assessment(sme_id: int, payload: AssessmentRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role not in CREDIT_ROLES and sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the business owner or a credit officer can run an assessment.")
    if sme.consent_given_at is None:
        raise HTTPException(status_code=400, detail="Record the business's consent before running a credit assessment.")
    if len(sme.financials) < 3:
        raise HTTPException(status_code=400, detail="At least 3 monthly cash-flow records are required. Add them under Cash-flow & financials first.")
    if payload.tenor_months > 120:
        raise HTTPException(status_code=400, detail="Tenor cannot exceed 120 months.")

    result = run_credit_assessment(sme, payload.requested_amount, payload.tenor_months, payload.purpose, payload.annual_rate)
    log_data_access(db, user, sme.id, "credit.assessment_run", resource_type="credit_assessment", purpose="credit_assessment", detail={"requested_amount": payload.requested_amount})
    assessment = CreditAssessment(
        sme_id=sme.id,
        requested_amount=payload.requested_amount,
        tenor_months=payload.tenor_months,
        purpose=payload.purpose,
        status="pending_review",
        pd_score=result["pd_score"],
        credit_score=result["credit_score"],
        risk_band=result["risk_band"],
        risk_label=result["risk_label"],
        recommendation=result["recommendation"],
        model_version=result["model_version"],
        metrics_snapshot=result["metrics_snapshot"],
        factors=result["factors"],
        risk_flags=result["risk_flags"],
        data_quality=result["data_quality"],
        affordability=result["affordability"],
        cashflow_summary=result["cashflow_summary"],
        narrative=result["narrative"],
        created_by=user.id,
    )
    # Keep the full factor list for audit traceability without widening the public payload.
    assessment.metrics_snapshot = {**result["metrics_snapshot"], "all_factors": result["all_factors"]}
    db.add(assessment)
    db.flush()
    audit(
        db,
        user,
        "credit.assessed",
        "credit_assessment",
        assessment.id,
        {
            "sme_id": sme.id,
            "pd": result["pd_score"],
            "credit_score": result["credit_score"],
            "recommendation": result["recommendation"],
            "requested_amount": payload.requested_amount,
            "model_version": result["model_version"],
            "initiated_by_role": user.role,
        },
    )
    db.commit()
    db.refresh(assessment)
    return _out(assessment, sme.business_name)


@router.get("/smes/{sme_id}/assessments", response_model=list[AssessmentOut])
def list_assessments(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    rows = db.scalars(select(CreditAssessment).where(CreditAssessment.sme_id == sme.id).order_by(CreditAssessment.created_at.desc())).all()
    return [_out(a, sme.business_name) for a in rows]


@router.get("/assessments/{assessment_id}", response_model=AssessmentOut)
def get_assessment(assessment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = _visible_assessment(assessment_id, db, user)
    return _out(a, a.sme.business_name if a.sme else None)


@router.post("/assessments/{assessment_id}/review", response_model=AssessmentOut)
def review_assessment(assessment_id: int, payload: ReviewRequest, user: User = Depends(require_roles(*CREDIT_ROLES)), db: Session = Depends(get_db)):
    a = _visible_assessment(assessment_id, db, user)
    if payload.decision not in ("approved", "declined", "referred", "conditional"):
        raise HTTPException(status_code=400, detail="Decision must be approved, declined, referred or conditional.")
    if len(payload.note.strip()) < 5:
        raise HTTPException(status_code=400, detail="A short reasoned note is required.")
    a.review_decision = payload.decision
    a.review_note = payload.note.strip()
    a.reviewed_by = user.id
    a.reviewed_at = datetime.now(timezone.utc)
    a.status = "reviewed"
    if payload.final_amount is not None:
        a.final_amount = payload.final_amount
    if payload.final_tenor is not None:
        a.final_tenor = payload.final_tenor
    audit(
        db,
        user,
        f"credit.review.{payload.decision}",
        "credit_assessment",
        a.id,
        {"model_recommendation": a.recommendation, "officer_decision": payload.decision, "note": payload.note[:500]},
    )
    db.commit()
    db.refresh(a)
    return _out(a, a.sme.business_name if a.sme else None)


@router.get("/model/credit/card")
def credit_model_card(user: User = Depends(get_current_user)):
    bundle = credit_bundle()
    metrics = bundle["metrics"]
    return {
        "version": bundle["version"],
        "trained_at": metrics.get("trained_at"),
        "metrics": metrics,
        "feature_labels": __import__("app.ml.train", fromlist=["FEATURE_LABELS"]).FEATURE_LABELS,
        "limitations": metrics.get("limitations", []),
        "oversight": metrics.get("oversight"),
        "disclaimer": "Trained on synthetic data for prototype demonstration. Not validated on real borrowers.",
    }


@router.get("/model/delay/card")
def delay_model_card(user: User = Depends(get_current_user)):
    bundle = __import__("app.ml.inference", fromlist=["delay_bundle"]).delay_bundle()
    return {"version": bundle["version"], "trained_at": bundle["metrics"].get("trained_at"), "metrics": bundle["metrics"], "limitations": bundle["metrics"].get("limitations", []), "disclaimer": "Trained on synthetic data for prototype demonstration."}


@router.get("/model/artifacts/summary")
def artifacts_summary(user: User = Depends(get_current_user)):
    with open(settings.artifact_dir + "/training_summary.json", encoding="utf-8") as f:
        return json.load(f)
