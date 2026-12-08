"""Cryptographic hashing, JWT handling, and opaque token utilities."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.config import get_settings
from app.core.exceptions import UnauthorizedError


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: str,
    role: str,
    email: str,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT access token containing user claims and a unique jti."""
    settings = get_settings()
    now = utc_now()
    delta = expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    expires_at = now + delta
    jti = secrets.token_urlsafe(16)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "email": email,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "jti", "exp"]},
        )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Authentication token has expired", code="TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token", code="TOKEN_INVALID") from exc


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe cryptographically random token."""
    return secrets.token_urlsafe(nbytes)


def generate_numeric_otp(digits: int = 6) -> str:
    """Generate a zero-padded cryptographically random numeric OTP."""
    upper = 10**digits
    value = secrets.randbelow(upper)
    return f"{value:0{digits}d}"


def hash_value(raw_value: str) -> str:
    """Return a SHA-256 hex digest for storing sensitive transient tokens/OTPs."""
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def verify_hashed_value(raw_value: str, expected_digest: str) -> bool:
    """Constant-time verification against a SHA-256 hex digest."""
    actual = hash_value(raw_value)
    return hmac.compare_digest(actual, expected_digest)
