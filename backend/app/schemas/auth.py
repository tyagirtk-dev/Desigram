import re
from pydantic import BaseModel, field_validator


class SendOTPRequest(BaseModel):
    mobile_number: str

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        if not re.match(r"^\+?[1-9]\d{7,14}$", v):
            raise ValueError("Enter a valid mobile number in international format, e.g. +91XXXXXXXXXX")
        return v


class VerifyOTPRequest(BaseModel):
    mobile_number: str
    otp: str


class RegisterRequest(BaseModel):
    mobile_number: str
    otp: str
    name: str
    user_id: str
    password: str

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, v: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_]{4,20}$", v):
            raise ValueError("User ID must be 4-20 characters: letters, numbers, underscore only")
        return v.lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class LoginRequest(BaseModel):
    identifier: str  # mobile number OR user_id
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPasswordSendOTPRequest(BaseModel):
    """Step 1 of Forgot Password: request an OTP for an existing account's mobile number."""
    mobile_number: str

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        if not re.match(r"^\+?[1-9]\d{7,14}$", v):
            raise ValueError("Enter a valid mobile number in international format, e.g. +91XXXXXXXXXX")
        return v


class ForgotPasswordVerifyOTPRequest(BaseModel):
    """Step 2: verify the OTP without consuming it yet (mirrors /auth/verify-otp)."""
    mobile_number: str
    otp: str


class ResetPasswordRequest(BaseModel):
    """Step 3: re-verify (and consume) the OTP, then set the new password."""
    mobile_number: str
    otp: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v
