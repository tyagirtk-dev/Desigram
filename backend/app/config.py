"""
Central application configuration.
All values are read from environment variables (or a .env file at the
project root) so the exact same codebase runs unmodified on:
  - Termux (Android)
  - Local machine
  - VPS / Docker / Cloud
No paths or secrets are hardcoded here.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the project root (two levels up from this file: backend/app/config.py -> project root)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "Private Chat App"
    APP_ENV: str = "development"
    SECRET_KEY: str = "insecure-dev-key-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Database
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'database' / 'app.db').as_posix()}"

    # JWT
    JWT_ALGORITHM: str = "HS256"

    # OTP
    OTP_LENGTH: int = 6
    OTP_EXPIRE_MINUTES: int = 5
    OTP_MAX_ATTEMPTS: int = 5
    SMS_PROVIDER: str = "console"

    MSG91_AUTH_KEY: str = ""
    MSG91_TEMPLATE_ID: str = ""
    MSG91_SENDER_ID: str = ""

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "ap-south-1"

    FAST2SMS_API_KEY: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"

    REDIS_URL: str = "redis://localhost:6379/0"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


settings = Settings()

# Make sure the local sqlite database directory exists (harmless on production/Postgres)
if settings.is_sqlite:
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

# Profile photos are stored on disk under frontend/static so they're served
# for free by the StaticFiles mount already set up in app.main (no new
# dependency, no new server needed).
AVATAR_UPLOAD_DIR = BASE_DIR / "frontend" / "static" / "uploads" / "avatars"
AVATAR_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
