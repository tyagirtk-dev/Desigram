from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator


class PublicUserOut(BaseModel):
    """Public-facing user representation. Mobile number is intentionally absent.
    is_online / last_seen are already privacy-filtered by the caller before
    this model is built (see routes.users.serialize_public_user)."""
    user_id: str
    name: str
    bio: Optional[str] = ""
    profile_photo_url: Optional[str] = None
    is_online: bool = False
    last_seen: Optional[datetime] = None

    model_config = {"from_attributes": True}


class MeOut(PublicUserOut):
    """Extended profile for the authenticated user viewing their own data."""
    mobile_number_masked: str
    allow_chat_requests: bool
    show_last_seen: bool
    show_online_status: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    profile_photo_url: Optional[str] = None
    allow_chat_requests: Optional[bool] = None
    show_last_seen: Optional[bool] = None
    show_online_status: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("Name cannot be empty")
        return v.strip() if v is not None else v

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v) > 255:
            raise ValueError("Bio must be 255 characters or fewer")
        return v


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("New password must be at least 8 characters")
        return v
