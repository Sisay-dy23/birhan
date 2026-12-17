from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from sqlalchemy import select

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import ConsentGrant, SME, User
from app.services import resolve_institution

bearer = HTTPBearer(auto_error=False)

STAFF_ROLES = {"admin", "credit_officer", "monitoring_officer", "fi_partner"}
CREDIT_ROLES = {"admin", "credit_officer"}
MONITORING_ROLES = {"admin", "monitoring_officer"}
ADMIN_ROLES = {"admin"}


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(creds.credentials)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    user = db.get(User, int(payload.get("sub", 0)))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found or disabled")
    request.state.user = user
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission for this action")
        return user

    return checker


def sme_shared_with_institution(db: Session, sme_id: int, institution_id: int | None) -> bool:
    """True only when the SME has an active, specific sharing consent for this institution."""
    if not institution_id:
        return False
    grant = db.scalar(
        select(ConsentGrant).where(
            ConsentGrant.sme_id == sme_id,
            ConsentGrant.institution_id == institution_id,
            ConsentGrant.purpose == "share_with_institution",
            ConsentGrant.status == "granted",
        )
    )
    return grant is not None


def can_view_sme(user: User, sme: SME, db: Session | None = None) -> bool:
    if user.role == "sme":
        return sme.user_id == user.id
    if user.role == "fi_partner":
        # Financing partners only see businesses that explicitly shared with their institution.
        if db is None:
            return False
        institution = resolve_institution(db, user)
        return sme_shared_with_institution(db, sme.id, institution.id if institution else None)
    if user.role in STAFF_ROLES:
        return True
    return False


def get_visible_sme(sme_id: int, db: Session, user: User) -> SME:
    sme = db.get(SME, sme_id)
    if sme is None:
        raise HTTPException(status_code=404, detail="Business not found")
    if not can_view_sme(user, sme, db):
        # Do not reveal whether the record exists.
        raise HTTPException(status_code=404, detail="Business not found")
    return sme
