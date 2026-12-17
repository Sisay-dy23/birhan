from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models import SME, User
from app.routers.smes import SECTORS, REGIONS
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services import audit, record_core_consents

router = APIRouter(prefix="/auth", tags=["auth"])

DEFAULT_SCOPE = {"credit_assessment": True, "project_monitoring": True, "data_retention_months": 84}


def _token_for(user: User) -> TokenResponse:
    token = create_access_token(str(user.id), user.role, {"name": user.full_name})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        role="sme",
        language=payload.language if payload.language in ("en", "am") else "en",
    )
    db.add(user)
    db.flush()
    if payload.business_name and payload.sector and payload.region and payload.city:
        sme = SME(
            user_id=user.id,
            business_name=payload.business_name.strip(),
            sector=payload.sector if payload.sector in SECTORS else SECTORS[2],
            region=payload.region if payload.region in REGIONS else REGIONS[0],
            city=payload.city.strip(),
            established_year=datetime.now(timezone.utc).year - 2,
            consent_given_at=datetime.now(timezone.utc),
            data_sharing_scope=DEFAULT_SCOPE,
            created_by_id=user.id,
        )
        db.add(sme)
        db.flush()
        record_core_consents(db, sme, user)
        audit(db, user, "sme.registered", "sme", sme.id, {"self_registered": True})
    audit(db, user, "auth.register", "user", user.id)
    db.commit()
    db.refresh(user)
    return _token_for(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been disabled.")
    audit(db, user, "auth.login", "user", user.id)
    db.commit()
    return _token_for(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
