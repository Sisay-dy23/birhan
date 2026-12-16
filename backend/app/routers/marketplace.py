from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import ADMIN_ROLES, STAFF_ROLES, get_current_user, require_roles
from app.ml.inference import match_sme_to_opportunity
from app.models import FundingOpportunity, SME, User
from app.schemas import OpportunityIn, OpportunityOut
from app.services import audit

router = APIRouter(tags=["marketplace"])


def _months_operating(sme: SME) -> float:
    today = date.today()
    return max(0.0, (today.year + today.month / 12.0) - sme.established_year) * 12.0


def _opp_out(opp: FundingOpportunity, sme: SME | None = None) -> dict:
    data = {c.name: getattr(opp, c.name) for c in opp.__table__.columns}
    if sme is not None:
        m = match_sme_to_opportunity(sme, opp, _months_operating(sme))
        data.update({"match_score": m["score"], "match_reasons": m["reasons"], "gaps": m["gaps"], "eligible": m["eligible"]})
    return data


@router.get("/opportunities", response_model=list[OpportunityOut])
def list_opportunities(user: User = Depends(get_current_user), db: Session = Depends(get_db), include_inactive: bool = False):
    stmt = select(FundingOpportunity)
    if user.role not in ADMIN_ROLES or not include_inactive:
        stmt = stmt.where(FundingOpportunity.is_active.is_(True))
    opps = db.scalars(stmt.order_by(FundingOpportunity.created_at.desc())).all()
    sme = None
    if user.role == "sme":
        sme = db.scalar(select(SME).where(SME.user_id == user.id).order_by(SME.created_at))
    out = [_opp_out(o, sme) for o in opps]
    if sme is not None:
        out.sort(key=lambda d: (d.get("eligible", False), d.get("match_score") or 0), reverse=True)
    return out


@router.get("/opportunities/{opp_id}", response_model=OpportunityOut)
def get_opportunity(opp_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    opp = db.get(FundingOpportunity, opp_id)
    if opp is None:
        raise HTTPException(status_code=404, detail="Funding opportunity not found")
    sme = None
    if user.role == "sme":
        sme = db.scalar(select(SME).where(SME.user_id == user.id).order_by(SME.created_at))
    return _opp_out(opp, sme)


@router.post("/opportunities", response_model=OpportunityOut, status_code=201)
def create_opportunity(payload: OpportunityIn, user: User = Depends(require_roles("admin", "fi_partner")), db: Session = Depends(get_db)):
    data = payload.model_dump()
    if user.role == "fi_partner":
        # Partner institutions can only publish under their own organisation name.
        data["provider"] = user.organization or user.full_name
    if data["min_amount"] > data["max_amount"]:
        raise HTTPException(status_code=400, detail="Minimum amount cannot exceed maximum amount.")
    if data["min_tenor"] > data["max_tenor"]:
        raise HTTPException(status_code=400, detail="Minimum tenor cannot exceed maximum tenor.")
    opp = FundingOpportunity(**data)
    db.add(opp)
    db.flush()
    audit(db, user, "opportunity.created", "funding_opportunity", opp.id, {"title": opp.title, "provider": opp.provider})
    db.commit()
    db.refresh(opp)
    return _opp_out(opp)


@router.patch("/opportunities/{opp_id}", response_model=OpportunityOut)
def update_opportunity(opp_id: int, payload: OpportunityIn, user: User = Depends(require_roles("admin", "fi_partner")), db: Session = Depends(get_db)):
    opp = db.get(FundingOpportunity, opp_id)
    if opp is None:
        raise HTTPException(status_code=404, detail="Funding opportunity not found")
    if user.role == "fi_partner" and opp.provider != (user.organization or user.full_name):
        raise HTTPException(status_code=403, detail="You can only edit opportunities published by your organisation.")
    data = payload.model_dump()
    if user.role == "fi_partner":
        data["provider"] = opp.provider
    for k, v in data.items():
        setattr(opp, k, v)
    audit(db, user, "opportunity.updated", "funding_opportunity", opp.id, {"title": opp.title})
    db.commit()
    db.refresh(opp)
    return _opp_out(opp)
