from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import SME, User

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


def can_view_sme(user: User, sme: SME) -> bool:
    if user.role in STAFF_ROLES:
        return True
    return sme.user_id == user.id


def get_visible_sme(sme_id: int, db: Session, user: User) -> SME:
    sme = db.get(SME, sme_id)
    if sme is None:
        raise HTTPException(status_code=404, detail="Business not found")
    if not can_view_sme(user, sme):
        # Do not reveal whether the record exists.
        raise HTTPException(status_code=404, detail="Business not found")
    return sme
