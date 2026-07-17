from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


def hash_value(value: str) -> str:
    return pwd_context.hash(value)


def verify_value(value: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(value, hashed)
    except Exception:
        return False


def create_access_token(subject: str, expires_minutes: Optional[int] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    # "iat" (issued-at) lets us revoke every token issued before a given moment,
    # which powers "change password" / "logout from all devices" without
    # needing a server-side token blacklist.
    payload = {"sub": subject, "iat": int(now.timestamp()), "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def credentials_exception():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _decode_token_payload(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise credentials_exception()


def decode_access_token(token: str) -> str:
    """Returns the internal user id (sub claim). Kept for backward compatibility
    with callers that only need the id (e.g. websocket auth used to call this)."""
    payload = _decode_token_payload(token)
    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception()
    return user_id


def get_user_from_token(db: Session, token: str) -> User:
    """Single source of truth for resolving a JWT to a live User row.
    Also enforces revocation: a token issued before user.token_valid_after
    (set on password change / reset / 'logout from all devices') is rejected.
    """
    payload = _decode_token_payload(token)
    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception()

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception()

    issued_at = payload.get("iat")
    if user.token_valid_after and issued_at is not None:
        token_issued = datetime.fromtimestamp(issued_at, tz=timezone.utc)
        valid_after = user.token_valid_after
        if valid_after.tzinfo is None:
            valid_after = valid_after.replace(tzinfo=timezone.utc)
        if token_issued < valid_after:
            raise credentials_exception()

    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    user = get_user_from_token(db, token)
    if user.status.value == "blocked":
        raise HTTPException(status_code=403, detail="This account has been blocked")
    if user.status.value == "deactivated":
        raise HTTPException(status_code=403, detail="This account has been deactivated")
    return user


def mask_mobile(mobile: str) -> str:
    """Used only for the user's own profile view - never shown to other users."""
    if len(mobile) <= 4:
        return "****"
    return mobile[:-8] + "****" + mobile[-4:] if len(mobile) > 8 else "***" + mobile[-4:]
