from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CREDIT_ROLES, STAFF_ROLES, get_current_user, get_visible_sme, require_roles
from app.integrations import integration_statuses, simulate_bank_summary, simulate_fayda_check
from app.models import User
from app.schemas import IntegrationBankSummaryIn, IntegrationFaydaCheckIn
from app.services import audit

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status")
def status(user: User = Depends(require_roles(*STAFF_ROLES))):
    """List external integration interfaces. All adapters are simulated mocks."""
    return {
        "live_integrations": 0,
        "mode": "simulated",
        "disclaimer": "No bank, mobile-money, credit bureau or Fayda integration is live. Adapters describe the contract for future partnerships and return clearly labelled simulated data.",
        "adapters": integration_statuses(),
    }


@router.post("/fayda/check")
def fayda_check(payload: IntegrationFaydaCheckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(payload.sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not permitted")
    if sme.consent_given_at is None:
        raise HTTPException(status_code=400, detail="Consent to data processing must be recorded before an identity check.")
    result = simulate_fayda_check(payload.fayda_number or sme.fayda_number or "")
    audit(db, user, "integration.fayda.simulated_check", "sme", sme.id, {"format_valid": result["format_valid"], "simulated": True})
    db.commit()
    return result


@router.post("/bank/summary")
def bank_summary(payload: IntegrationBankSummaryIn, user: User = Depends(require_roles(*CREDIT_ROLES)), db: Session = Depends(get_db)):
    sme = get_visible_sme(payload.sme_id, db, user)
    if sme.consent_given_at is None:
        raise HTTPException(status_code=400, detail="Consent to data processing must be recorded before requesting a bank summary.")
    result = simulate_bank_summary(sme.id, payload.months)
    audit(db, user, "integration.bank.simulated_summary", "sme", sme.id, {"months": payload.months, "simulated": True})
    db.commit()
    return result
