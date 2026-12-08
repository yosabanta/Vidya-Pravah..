"""Shared input validation utilities for VidyaPravah schemas and services."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email

from app.config import get_settings

VALID_HOSTELS = frozenset({"H1", "H2"})
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def normalize_email(email: str) -> str:
    """Validate and normalize an email address."""
    try:
        is_dev = get_settings().app_env == "development"
        result = validate_email(
            email.strip(),
            check_deliverability=False,
            test_environment=is_dev,
        )
        return result.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email address: {exc}") from exc


def validate_password_strength(password: str) -> str:
    """Enforce baseline password complexity without storing or logging the value."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters long")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password cannot exceed {PASSWORD_MAX_LENGTH} characters")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Password must include at least one letter and one digit")
    return password


def validate_optional_hostel(hostel: str | None) -> str | None:
    """Normalize and validate optional hostel identifier (H1 or H2)."""
    if hostel is None:
        return None
    cleaned = hostel.strip().upper()
    if not cleaned:
        return None
    if cleaned not in VALID_HOSTELS:
        raise ValueError("Hostel must be 'H1' or 'H2'")
    return cleaned


def validate_http_url(url: str) -> str:
    """Ensure a URL uses http or https with a valid network host."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid http:// or https:// address")
    return cleaned


def clean_text(value: str, min_length: int = 1, max_length: int = 2000) -> str:
    """Trim whitespace and enforce length bounds."""
    cleaned = value.strip()
    if len(cleaned) < min_length:
        raise ValueError(f"Value must be at least {min_length} character(s)")
    if len(cleaned) > max_length:
        raise ValueError(f"Value cannot exceed {max_length} characters")
    return cleaned
