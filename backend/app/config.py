"""Application configuration loaded securely from environment variables."""

from __future__ import annotations

import base64
import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=_BACKEND_ENV_PATH, override=False)

# Ephemeral per-process fallback keys ONLY for development when env vars are omitted.
# Kept strictly separate from one another; never reuse JWT_SECRET for biometric encryption.
_EPHEMERAL_JWT_SECRET = secrets.token_urlsafe(48)
_EPHEMERAL_BIOMETRIC_KEY = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


class Settings(BaseSettings):
    """Typed application settings loaded from backend/.env and environment."""

    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="VidyaPravah API", validation_alias="APP_NAME")
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    jwt_secret: str = Field(
        default_factory=lambda: os.getenv("JWT_SECRET") or _EPHEMERAL_JWT_SECRET,
        validation_alias="JWT_SECRET",
    )
    jwt_algorithm: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=60, validation_alias="JWT_EXPIRE_MINUTES")
    cors_origins_raw: str = Field(
        default=(
            "http://127.0.0.1:5500,http://localhost:5500,"
            "http://127.0.0.1:8080,http://localhost:8080,"
            "http://127.0.0.1:8000,http://localhost:8000"
        ),
        validation_alias="CORS_ORIGINS",
    )
    expose_mock_otp: bool = Field(default=False, validation_alias="EXPOSE_MOCK_OTP")
    rate_limit_enabled: bool = Field(default=True, validation_alias="RATE_LIMIT_ENABLED")

    mongodb_uri: str = Field(default="", validation_alias="MONGODB_URI")
    mongodb_db_name: str = Field(default="vidyapravah", validation_alias="MONGODB_DB_NAME")
    mongodb_server_selection_timeout_ms: int = Field(
        default=5000, validation_alias="MONGODB_TIMEOUT_MS"
    )
    mongodb_connect_timeout_ms: int = Field(
        default=5000, validation_alias="MONGODB_CONNECT_TIMEOUT_MS"
    )

    biometric_encryption_key: str = Field(
        default="", validation_alias="BIOMETRIC_ENCRYPTION_KEY"
    )
    biometric_distance_threshold: float = Field(
        default=0.55, validation_alias="BIOMETRIC_DISTANCE_THRESHOLD"
    )
    biometric_consent_version: str = "v1.0"
    liveness_challenge_ttl_seconds: int = 45
    biometric_receipt_ttl_seconds: int = 60

    gatepass_default_ttl_hours: int = 24
    attendance_token_ttl_seconds: int = 30
    help_otp_ttl_minutes: int = 10
    help_otp_max_attempts: int = 3

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    def resolve_biometric_key_bytes(self) -> bytes:
        """Resolve a 32-byte AES-256 key strictly separate from jwt_secret."""
        raw = self.biometric_encryption_key.strip()
        if not raw:
            if self.app_env.lower() == "development":
                raw = _EPHEMERAL_BIOMETRIC_KEY
            else:
                raise ValueError(
                    "BIOMETRIC_ENCRYPTION_KEY must be configured in non-development environments."
                )

        if raw == self.jwt_secret:
            raise ValueError(
                "BIOMETRIC_ENCRYPTION_KEY must never equal JWT_SECRET."
            )

        # Accept 64-char hex or base64/urlsafe-base64 encoded 32-byte key
        if len(raw) == 64:
            try:
                key_bytes = bytes.fromhex(raw)
                if len(key_bytes) == 32:
                    return key_bytes
            except ValueError:
                pass

        padded = raw + "=" * (-len(raw) % 4)
        for decoder in (base64.urlsafe_b64decode, base64.b64decode):
            try:
                decoded = decoder(padded)
                if len(decoded) == 32:
                    return decoded
            except Exception:
                continue

        raise ValueError(
            "BIOMETRIC_ENCRYPTION_KEY must decode to exactly 32 bytes (base64/urlsafe-base64 or 64-char hex)."
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
