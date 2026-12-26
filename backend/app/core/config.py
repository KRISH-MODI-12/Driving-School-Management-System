"""Application settings loaded from environment variables."""

import secrets
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized, environment-driven configuration for DriveX."""

    APP_NAME: str = "DriveX"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    SECRET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALGORITHM: str = "HS256"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'drivex.db').as_posix()}"

    # Redis (shared security state for multi-worker deployments)
    REDIS_URL: str = ""
    REDIS_REQUIRED: bool = False
    REDIS_CONNECTION_TIMEOUT: float = 2.0
    REDIS_KEY_PREFIX: str = "drivex:"

    BACKUP_DIR: str = str(BACKEND_DIR / "backups")
    BACKUP_RETENTION_COUNT: int = 14
    UPLOAD_DIR: str = str(BACKEND_DIR / "storage" / "uploads")

    # Scheduling & Localization
    SCHOOL_TIMEZONE: str = "Asia/Kolkata"
    CANCELLATION_CUTOFF_HOURS: int = 3
    REMINDER_LOOKAHEAD_DAYS: int = 30
    REMINDER_INTERVAL_MINUTES: int = 60
    ENABLE_BACKGROUND_REMINDERS: bool = True

    # Configurable Driving School GST & Billing Details (never invented)
    SCHOOL_LEGAL_NAME: str = "DriveX Driving School"
    SCHOOL_ADDRESS: str = ""
    SCHOOL_GSTIN: str = ""
    GST_SUPPLY_MODE: str = "intrastate"  # intrastate (CGST+SGST) | interstate (IGST)

    # Financial & Theory Test Defaults (explicitly configurable, not hardcoded)
    DEFAULT_GST_RATE_PERCENT: str = "0.00"
    THEORY_PASS_PERCENT: str = "60.00"

    # Learner's Licence Rules (configurable)
    LL_MIN_WAIT_DAYS: int = 30
    LL_VALIDITY_MONTHS: int = 6

    # AI Driving Coach (replaceable provider: rule_based | gemini)
    AI_PROVIDER: str = "rule_based"
    AI_API_KEY: str = ""
    AI_MODEL_NAME: str = "gemini-2.0-flash"

    # Computer Vision Analysis (Phase 9)
    CV_MAX_VIDEO_MB: int = 100
    CV_MAX_VIDEO_DURATION_SEC: int = 600
    CV_SAMPLE_FPS: float = 1.0
    CV_PROCESS_WIDTH: int = 640
    CV_CONFIDENCE_THRESHOLD: float = 0.45
    CV_USE_GPU: bool = False
    CV_VIDEO_RETENTION_DAYS: int = 30

    # Demo data visibility (strictly disabled in non-development environments)
    DEMO_MODE: bool | None = None

    SEED_ADMIN_EMAIL: str = ""
    SEED_ADMIN_PASSWORD: str = ""
    SEED_ADMIN_NAME: str = "DriveX Administrator"

    @property
    def is_demo_mode_enabled(self) -> bool:
        """Allow demo records only in development when DEMO_MODE is not explicitly false."""
        if self.APP_ENV != "development":
            return False
        return True if self.DEMO_MODE is None else bool(self.DEMO_MODE)

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize postgres:// or postgresql:// URLs to SQLAlchemy psycopg v3 driver."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def ensure_secret_key(cls, value: str, info) -> str:
        """Use provided SECRET_KEY or a machine-local dev key persisted across reloads."""
        if value and value != "CHANGE_ME_TO_A_LONG_RANDOM_SECRET_KEY":
            return value
        app_env = info.data.get("APP_ENV", "development")
        if app_env != "development":
            raise ValueError("SECRET_KEY must be set in non-development environments.")
        dev_key_file = Path(tempfile.gettempdir()) / "drivex_dev_secret.key"
        try:
            if dev_key_file.exists():
                existing = dev_key_file.read_text(encoding="utf-8").strip()
                if len(existing) >= 32:
                    return existing
            generated = secrets.token_urlsafe(48)
            dev_key_file.write_text(generated, encoding="utf-8")
            return generated
        except OSError:
            return secrets.token_urlsafe(48)

    @field_validator("REDIS_REQUIRED", mode="after")
    @classmethod
    def ensure_redis_in_production(cls, value: bool, info) -> bool:
        app_env = info.data.get("APP_ENV", "development")
        redis_url = info.data.get("REDIS_URL", "")
        if app_env != "development":
            if not redis_url:
                raise ValueError("REDIS_URL must be set in non-development environments.")
            return True
        if value and not redis_url:
            raise ValueError("REDIS_URL must be set when REDIS_REQUIRED is true.")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
