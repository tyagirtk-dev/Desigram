from fastapi import APIRouter, Depends, HTTPException, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserStatus
from datetime import datetime, timezone

from app.schemas.auth import (
    SendOTPRequest, VerifyOTPRequest, RegisterRequest, LoginRequest, TokenResponse,
    ForgotPasswordSendOTPRequest, ForgotPasswordVerifyOTPRequest, ResetPasswordRequest,
)
from app.services.otp_service import issue_otp, verify_otp
from app.services.security import hash_value, verify_value, create_access_token

router = APIRouter(prefix="/api/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)


@router.post("/send-otp")
@limiter.limit("5/minute")
def send_otp(request: Request, payload: SendOTPRequest, db: Session = Depends(get_db)):
    """Step 1 of registration/login: send an OTP to the mobile number."""
    issue_otp(db, payload.mobile_number)
    return {"message": "OTP sent successfully"}


@router.post("/verify-otp")
def verify_otp_endpoint(payload: VerifyOTPRequest, db: Session = Depends(get_db)):
    """Step 2: verify the OTP without yet creating the account or consuming it."""
    verify_otp(db, payload.mobile_number, payload.otp, consume=False)
    return {"message": "OTP verified", "verified": True}


@router.post("/register", response_model=TokenResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Step 3: verify OTP (again, to prevent replay of a stale 'verified' flag) and create the account."""
    verify_otp(db, payload.mobile_number, payload.otp)

    if db.query(User).filter(User.mobile_number == payload.mobile_number).first():
        raise HTTPException(status_code=400, detail="An account with this mobile number already exists")
    if db.query(User).filter(User.user_id == payload.user_id).first():
        raise HTTPException(status_code=400, detail="This User ID is already taken")

    user = User(
        user_id=payload.user_id,
        name=payload.name,
        mobile_number=payload.mobile_number,
        password_hash=hash_value(payload.password),
        otp_verified=True,
        status=UserStatus.active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token)


# ---------------------------------------------------------------------------
# Forgot Password - uses ONLY the existing OTP service (app.services.otp_service)
# and the existing SMS abstraction. No external provider is added.
# Mirrors the send-otp -> verify-otp -> register pattern above: OTP is checked
# without consuming it first (fast UX feedback), then re-checked and consumed
# atomically at the final reset step to prevent replay.
# ---------------------------------------------------------------------------
@router.post("/forgot-password/send-otp")
@limiter.limit("5/minute")
def forgot_password_send_otp(request: Request, payload: ForgotPasswordSendOTPRequest, db: Session = Depends(get_db)):
    """Step 1: send an OTP, but only for a mobile number that has a real account."""
    user = db.query(User).filter(User.mobile_number == payload.mobile_number).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with this mobile number")
    issue_otp(db, payload.mobile_number)
    return {"message": "OTP sent successfully"}


@router.post("/forgot-password/verify-otp")
def forgot_password_verify_otp(payload: ForgotPasswordVerifyOTPRequest, db: Session = Depends(get_db)):
    """Step 2: verify the OTP without consuming it, so the UI can move to the 'set new password' screen."""
    user = db.query(User).filter(User.mobile_number == payload.mobile_number).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with this mobile number")
    verify_otp(db, payload.mobile_number, payload.otp, consume=False)
    return {"message": "OTP verified", "verified": True}


@router.post("/forgot-password/reset", response_model=TokenResponse)
def forgot_password_reset(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Step 3: mandatory re-verification (and consumption) of the OTP, then reset the password.
    All existing sessions are revoked (token_valid_after bumped) since the old password
    is no longer trusted; a fresh token is issued so the user is logged in immediately."""
    user = db.query(User).filter(User.mobile_number == payload.mobile_number).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with this mobile number")

    verify_otp(db, payload.mobile_number, payload.otp, consume=True)

    user.password_hash = hash_value(payload.new_password)
    user.token_valid_after = datetime.now(timezone.utc)
    db.commit()

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Login using either mobile number or public User ID, plus password."""
    user = (
        db.query(User)
        .filter((User.mobile_number == payload.identifier) | (User.user_id == payload.identifier.lower()))
        .first()
    )
    if not user or not verify_value(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if user.status == UserStatus.blocked:
        raise HTTPException(status_code=403, detail="This account has been blocked")
    if user.status == UserStatus.deactivated:
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token)
