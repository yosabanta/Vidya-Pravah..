"""Authentication request and response schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text, validate_optional_hostel
from app.schemas.user import UserPublic


class RegisterStudentRequest(BaseModel):
    """Public registration schema strictly scoped to STUDENT accounts."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=8, max_length=128)
    roll_number: str | None = Field(default=None, max_length=40)
    registration_number: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=80)
    semester: str | None = Field(default=None, max_length=20)
    hostel: str | None = None
    room_number: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=20)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return clean_text(v, 2, 100)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)


class BootstrapAdminRequest(BaseModel):
    """First-time institutional Admin setup (succeeds only when zero Admins exist)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=8, max_length=128)
    employee_id: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=80)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return clean_text(v, 2, 100)


class LoginRequest(BaseModel):
    """Email/identifier + password login schema."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """JWT authentication response payload."""

    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: UserPublic


class AuthStatusMessage(BaseModel):
    """Simple message response for logout or auth status actions."""

    message: str
