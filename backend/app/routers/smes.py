from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import (
    ADMIN_ROLES,
    CREDIT_ROLES,
    STAFF_ROLES,
    can_view_sme,
    get_current_user,
    get_visible_sme,
    require_roles,
)
from app.financial_quality import assess_data_quality
from app.ml.inference import analyze_cashflow
from app.models import AuditLog, ConsentGrant, FinancialRecord, SME, User
from app.schemas import (
    AuditLogOut,
    CashflowAnalysisOut,
    FinancialRecordIn,
    FinancialRecordOut,
    HumanReviewRequestIn,
    SMECreate,
    SMEOut,
    SMEUpdate,
    VerificationUpdate,
)
from app.privacy_policy import PURPOSE_MAP, STATEMENT_VERSION
from app.services import audit, log_data_access, record_core_consents, resolve_institution, serialize_sme, upsert_alert

router = APIRouter(tags=["smes"])

SECTORS = [
    "Agriculture & Agro-processing",
    "Manufacturing & Textiles",
    "Retail & Wholesale Trade",
    "Construction & Materials",
    "Transport & Logistics",
    "Hospitality & Tourism",
    "ICT & Professional Services",
    "Health & Education Services",
]
REGIONS = [
    "Addis Ababa",
    "Oromia",
    "Amhara",
    "Sidama",
    "South Ethiopia",
    "Southwest Ethiopia",
    "Tigray",
    "Somali",
    "Afar",
    "Central Ethiopia",
    "Benishangul-Gumuz",
    "Gambella",
    "Harari",
    "Dire Dawa",
]
FINANCIAL_SOURCES = ["declared", "bank_statement", "mobile_money", "assessor"]
DOC_TYPES = ["receipt", "invoice", "photo", "contract", "bank_statement", "inspection", "other"]
DEFAULT_SCOPE = {"credit_assessment": True, "project_monitoring": True, "data_retention_months": 84}


@router.get("/meta/options")
def options():
    return {
        "sectors": SECTORS,
        "regions": REGIONS,
        "financial_sources": FINANCIAL_SOURCES,
        "doc_types": DOC_TYPES,
        "roles": ["sme", "credit_officer", "monitoring_officer", "fi_partner", "admin"],
    }


def _sme_out(sme: SME) -> dict:
    return serialize_sme(sme)


@router.get("/smes", response_model=list[SMEOut])
def list_smes(
    q: str | None = None,
    verification_status: str | None = None,
    region: str | None = None,
    sector: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(SME)
    if user.role == "sme":
        stmt = stmt.where(SME.user_id == user.id)
    elif user.role == "fi_partner":
        # Financing partners only see businesses that explicitly shared with their institution.
        inst = resolve_institution(db, user)
        if inst is None:
            return []
        shared_ids = db.scalars(
            select(ConsentGrant.sme_id).where(
                ConsentGrant.institution_id == inst.id,
                ConsentGrant.purpose == "share_with_institution",
                ConsentGrant.status == "granted",
            )
        ).all()
        stmt = stmt.where(SME.id.in_(set(shared_ids)))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(SME.business_name.ilike(like) | SME.city.ilike(like) | SME.sector.ilike(like))
    if verification_status:
        stmt = stmt.where(SME.verification_status == verification_status)
    if region:
        stmt = stmt.where(SME.region == region)
    if sector:
        stmt = stmt.where(SME.sector == sector)
    rows = db.scalars(stmt.order_by(SME.created_at.desc()).limit(500)).all()
    return [_sme_out(s) for s in rows]


@router.post("/smes", response_model=SMEOut, status_code=201)
def create_sme(payload: SMECreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = payload.model_dump()
    if user.role == "sme":
        data["user_id"] = user.id
        data["created_by_id"] = user.id
    else:
        data["created_by_id"] = user.id
    if data.get("data_sharing_scope") is None:
        data["data_sharing_scope"] = DEFAULT_SCOPE
    sme = SME(**data, consent_given_at=datetime.now(timezone.utc))
    db.add(sme)
    db.flush()
    record_core_consents(db, sme, user)
    audit(db, user, "sme.created", "sme", sme.id, {"assisted": user.role != "sme", "business_name": sme.business_name})
    db.commit()
    db.refresh(sme)
    return _sme_out(sme)


@router.get("/smes/{sme_id}", response_model=SMEOut)
def get_sme(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role != "sme":
        log_data_access(
            db,
            user,
            sme.id,
            "profile.viewed",
            resource_type="profile",
            purpose="financing_assessment" if user.role != "monitoring_officer" else "project_monitoring",
            detail={"role": user.role},
        )
        audit(db, user, "sme.profile_accessed", "sme", sme.id, {"role": user.role})
        db.commit()
    return _sme_out(sme)


@router.patch("/smes/{sme_id}", response_model=SMEOut)
def update_sme(sme_id: int, payload: SMEUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if not can_view_sme(user, sme, db):
        raise HTTPException(status_code=403, detail="Not permitted")
    if user.role != "sme":
        log_data_access(db, user, sme.id, "profile.updated", resource_type="profile", purpose="administrative_update", detail={"role": user.role})
        if any(k in data for k in ("data_sharing_scope",)):
            audit(db, user, "privacy.sharing_scope_changed", "sme", sme.id, {"scope": data.get("data_sharing_scope")})
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None or k in ("sub_sector", "woreda", "description", "phone", "tin", "license_number", "fayda_number", "owner_age", "data_sharing_scope"):
            setattr(sme, k, v)
    if data.get("owner_gender") == "female":
        sme.women_owned = True
    audit(db, user, "sme.updated", "sme", sme.id, {"fields": sorted(data.keys())})
    db.commit()
    db.refresh(sme)
    return _sme_out(sme)


@router.post("/smes/{sme_id}/consent", response_model=SMEOut)
def record_consent(sme_id: int, scope: dict | None = Body(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    sme.consent_given_at = datetime.now(timezone.utc)
    sme.data_sharing_scope = scope or DEFAULT_SCOPE
    audit(db, user, "sme.consent_recorded", "sme", sme.id, {"scope": sme.data_sharing_scope})
    db.commit()
    db.refresh(sme)
    return _sme_out(sme)


@router.patch("/smes/{sme_id}/verification", response_model=SMEOut)
def verify_sme(sme_id: int, payload: VerificationUpdate, user: User = Depends(require_roles(*CREDIT_ROLES)), db: Session = Depends(get_db)):
    if payload.decision not in ("verified", "rejected", "pending"):
        raise HTTPException(status_code=400, detail="Decision must be verified, rejected or pending.")
    sme = get_visible_sme(sme_id, db, user)
    if payload.decision == "rejected" and not (payload.notes or "").strip():
        raise HTTPException(status_code=400, detail="A reason is required when rejecting verification.")
    sme.verification_status = payload.decision
    sme.verification_notes = payload.notes
    sme.verified_by = user.id if payload.decision in ("verified", "rejected") else None
    sme.verified_at = datetime.now(timezone.utc) if payload.decision in ("verified", "rejected") else None
    audit(db, user, f"sme.verification.{payload.decision}", "sme", sme.id, {"notes": payload.notes})
    db.commit()
    db.refresh(sme)
    return _sme_out(sme)


@router.get("/smes/{sme_id}/financials", response_model=list[FinancialRecordOut])
def list_financials(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role != "sme":
        log_data_access(
            db,
            user,
            sme.id,
            "financials.viewed",
            resource_type="financial_records",
            purpose="financing_assessment" if user.role != "monitoring_officer" else "project_monitoring",
            detail={"role": user.role, "months": len(sme.financials)},
        )
        db.commit()
    return sorted(sme.financials, key=lambda r: (r.period, r.source))


@router.post("/smes/{sme_id}/financials", response_model=FinancialRecordOut, status_code=201)
def upsert_financial(sme_id: int, payload: FinancialRecordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role not in STAFF_ROLES and payload.source in ("bank_statement", "assessor"):
        raise HTTPException(status_code=403, detail="Only a bank or an officer can record a verified bank statement.")
    if payload.source not in FINANCIAL_SOURCES:
        raise HTTPException(status_code=400, detail="Unknown source.")
    if payload.digital_inflow > payload.revenue * 1.5 and payload.revenue > 0:
        # Allowed (could be transfers), but it will be flagged by the engine.
        pass
    existing = db.scalar(
        select(FinancialRecord).where(
            FinancialRecord.sme_id == sme.id, FinancialRecord.period == payload.period, FinancialRecord.source == payload.source
        )
    )
    if existing:
        for k, v in payload.model_dump().items():
            setattr(existing, k, v)
        rec = existing
    else:
        rec = FinancialRecord(sme_id=sme.id, **payload.model_dump())
        db.add(rec)
    db.flush()
    audit(db, user, "financials.upserted", "sme", sme.id, {"period": payload.period, "source": payload.source})
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/smes/{sme_id}/financials/{record_id}", status_code=204)
def delete_financial(sme_id: int, record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    rec = db.get(FinancialRecord, record_id)
    if rec is None or rec.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Record not found")
    if user.role == "sme" and rec.source != "declared":
        raise HTTPException(status_code=403, detail="Verified records cannot be removed by the business.")
    db.delete(rec)
    audit(db, user, "financials.deleted", "sme", sme.id, {"record_id": record_id})
    db.commit()
    return None


@router.get("/smes/{sme_id}/cashflow", response_model=CashflowAnalysisOut)
def cashflow(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    return analyze_cashflow(sme)


@router.get("/smes/{sme_id}/data-quality")
def data_quality(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Provenance and consistency report: verified / unverified / estimated / missing."""
    sme = get_visible_sme(sme_id, db, user)
    return assess_data_quality(sme)


@router.post("/smes/{sme_id}/review-request", status_code=201)
def request_human_review(sme_id: int, payload: HumanReviewRequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Applicant (or officer on their behalf) asks for human review / correction of data."""
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not permitted")
    if payload.assessment_id is not None:
        if not any(a.id == payload.assessment_id for a in sme.assessments):
            raise HTTPException(status_code=404, detail="Assessment not found for this business.")
    message = payload.reason.strip()
    if payload.correction_note:
        message += f" Correction requested: {payload.correction_note.strip()}"
    alert = upsert_alert(
        db,
        dedupe_key=f"review_request:{sme.id}:{payload.assessment_id or 0}",
        alert_type="human_review_request",
        severity="medium",
        title=f"{sme.business_name}: human review requested",
        message=message,
        sme_id=sme.id,
        metadata={
            "reason": payload.reason.strip(),
            "correction_note": payload.correction_note,
            "assessment_id": payload.assessment_id,
            "requested_by_role": user.role,
            "note": "This is a request for a person to check the information; it is not a credit decision.",
        },
    )
    audit(db, user, "sme.human_review_requested", "sme", sme.id, {"assessment_id": payload.assessment_id, "reason": payload.reason.strip()[:500]})
    db.commit()
    db.refresh(alert)
    return {
        "status": "submitted",
        "alert_id": alert.id,
        "message": "A credit officer will review your request. You can update your profile and financial records at any time.",
    }


@router.get("/smes/{sme_id}/audit", response_model=list[AuditLogOut])
def sme_audit_history(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Audit history for a business: profile changes, financials, verification and assessments."""
    sme = get_visible_sme(sme_id, db, user)
    own_rows = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.entity_type == "sme", AuditLog.entity_id == str(sme.id))
            .order_by(AuditLog.created_at.desc())
            .limit(100)
        ).all()
    )
    assessment_rows = [
        row
        for row in db.scalars(
            select(AuditLog)
            .where(AuditLog.entity_type == "credit_assessment")
            .order_by(AuditLog.created_at.desc())
            .limit(400)
        ).all()
        if (row.detail or {}).get("sme_id") == sme.id
    ][:50]
    rows = sorted(own_rows + assessment_rows, key=lambda r: r.created_at, reverse=True)[:120]
    names = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    out = []
    for r in rows:
        d = {c.name: getattr(r, c.name) for c in r.__table__.columns}
        d["actor_name"] = names.get(r.actor_id)
        out.append(d)
    return out
