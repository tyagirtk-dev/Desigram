import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.config import settings
from app.models.otp import OTP
from app.services.security import hash_value, verify_value
from app.services.sms_service import send_otp_sms


def generate_otp() -> str:
    lower = 10 ** (settings.OTP_LENGTH - 1)
    upper = (10 ** settings.OTP_LENGTH) - 1
    return str(random.randint(lower, upper))


def issue_otp(db: Session, mobile_number: str) -> None:
    otp_code = generate_otp()
    record = OTP(
        mobile_number=mobile_number,
        otp_hash=hash_value(otp_code),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
    )
    db.add(record)
    db.commit()
    send_otp_sms(mobile_number, otp_code)


def verify_otp(db: Session, mobile_number: str, otp_code: str, consume: bool = True) -> bool:
    record = (
        db.query(OTP)
        .filter(OTP.mobile_number == mobile_number, OTP.is_used == False)  # noqa: E712
        .order_by(OTP.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(status_code=400, detail="No OTP request found. Please request a new OTP.")

    if record.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many attempts. Please request a new OTP.")

    now = datetime.now(timezone.utc)
    expires_at = record.expires_at.replace(tzinfo=timezone.utc) if record.expires_at.tzinfo is None else record.expires_at
    if now > expires_at:
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new one.")

    record.attempts += 1

    if not verify_value(otp_code, record.otp_hash):
        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect OTP.")

    if consume:
        record.is_used = True
    db.commit()
    return True
