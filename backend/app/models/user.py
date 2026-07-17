import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Boolean, DateTime, Enum
from app.database import Base


class UserStatus(str, enum.Enum):
    active = "active"
    deactivated = "deactivated"
    blocked = "blocked"


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(32), unique=True, index=True, nullable=False)   # public @handle, e.g. rtk786
    name = Column(String(120), nullable=False)
    bio = Column(String(255), nullable=True, default="")
    profile_photo_url = Column(String(255), nullable=True)

    # PRIVATE - never exposed via any public API response
    mobile_number = Column(String(20), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)

    otp_verified = Column(Boolean, default=False)
    status = Column(Enum(UserStatus), default=UserStatus.active)

    allow_chat_requests = Column(Boolean, default=True)
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Privacy controls (WhatsApp-style profile settings)
    show_last_seen = Column(Boolean, default=True, nullable=False, server_default="1")
    show_online_status = Column(Boolean, default=True, nullable=False, server_default="1")

    # Bumped whenever the user changes password / resets password / hits
    # "logout from all devices". Any JWT issued (iat) before this timestamp
    # is treated as revoked - see services/security.get_user_from_token.
    token_valid_after = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
