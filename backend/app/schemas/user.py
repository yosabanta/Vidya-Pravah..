"""User response and update schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.permissions import Role
from app.core.validators import clean_text, validate_optional_hostel


class UserPublic(BaseModel):
    """Public representation of a user (never exposes password_hash)."""

    id: str
    name: str
    email: str
    role: Role
    status: str
    hostel: str | None = None
    room_number: str | None = None
    roll_number: str | None = None
    registration_number: str | None = None
    employee_id: str | None = None
    department: str | None = None
    semester: str | None = None
    cgpa: float | None = None
    phone: str | None = None
    skills: list[str] = Field(default_factory=list)
    completed_courses: list[str] = Field(default_factory=list)
    biometric_enrolled: bool = False
    biometric_consent: bool = False
    created_at: str
    updated_at: str


class UserSelfUpdateRequest(BaseModel):
    """Fields an authenticated user may safely update on their own profile."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    department: str | None = Field(default=None, max_length=80)
    semester: str | None = Field(default=None, max_length=20)
    room_number: str | None = Field(default=None, max_length=20)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    skills: list[str] | None = None
    completed_courses: list[str] | None = None

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str | None) -> str | None:
        return clean_text(v, 2, 100) if v is not None else None


class AdminCreateUserRequest(BaseModel):
    """Admin-only schema to provision any of the 8 approved institutional roles."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=8, max_length=128)
    role: Role
    hostel: str | None = None
    room_number: str | None = Field(default=None, max_length=20)
    roll_number: str | None = Field(default=None, max_length=40)
    registration_number: str | None = Field(default=None, max_length=40)
    employee_id: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=80)
    semester: str | None = Field(default=None, max_length=20)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return clean_text(v, 2, 100)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)


class AdminUpdateUserRequest(BaseModel):
    """Admin-only update payload for managing user roles, status, and hostel assignment."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    role: Role | None = None
    status: str | None = Field(default=None, pattern="^(active|inactive)$")
    hostel: str | None = None
    room_number: str | None = Field(default=None, max_length=20)
    roll_number: str | None = Field(default=None, max_length=40)
    registration_number: str | None = Field(default=None, max_length=40)
    employee_id: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=80)
    semester: str | None = Field(default=None, max_length=20)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)
