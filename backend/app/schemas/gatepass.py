"""Gate pass, QR token, Segno QR display, and guard verification schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text, validate_optional_hostel

PassType = Literal["Day Out", "Weekend", "Medical", "Home Leave", "Emergency"]


class GatePassCreateRequest(BaseModel):
    """Student gate pass application payload."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500)
    destination: str = Field(..., min_length=2, max_length=200)
    pass_type: PassType = "Day Out"
    hostel: str | None = None
    departure_time: str = Field(..., min_length=4, max_length=64)
    expected_return_time: str = Field(..., min_length=4, max_length=64)
    emergency_contact: str | None = Field(default=None, max_length=30)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        return clean_text(v, 3, 500)

    @field_validator("destination")
    @classmethod
    def _clean_dest(cls, v: str) -> str:
        return clean_text(v, 2, 200)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)


class GatePassDecisionRequest(BaseModel):
    """Warden/Hostel Faculty/Admin decision on a gate pass."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["Approved", "Rejected"]
    note: str | None = Field(default=None, max_length=500)
    token_ttl_hours: int = Field(default=24, ge=1, le=168)


class GatePassRevokeRequest(BaseModel):
    """Warden/Hostel Faculty/Admin revocation of an active gate pass QR."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="Revoked by hostel authority", min_length=3, max_length=300)


class GatePassVerifyRequest(BaseModel):
    """Guard gate verification payload containing the opaque QR token string."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=4, max_length=256)


class GatePassTokenResponse(BaseModel):
    """Single-use unpredictable gate pass QR token metadata."""

    id: str
    gate_pass_id: str
    student_id: str
    token: str | None = None
    token_preview: str | None = None
    status: str
    issued_at: str
    expires_at: str
    used_at: str | None = None
    revoked_at: str | None = None


class GatePassQrSvgResponse(BaseModel):
    """Segno-generated QR payload containing strictly the opaque backend token."""

    gate_pass_id: str
    token: str
    status: str
    expires_at: str
    qr_svg: str
    qr_data_uri: str


class GatePassResponse(BaseModel):
    """Gate pass application and current state."""

    id: str
    student_id: str
    student_name: str
    roll_number: str | None = None
    hostel: str
    reason: str
    destination: str
    pass_type: str
    departure_time: str
    expected_return_time: str
    emergency_contact: str | None = None
    status: str
    decided_by: str | None = None
    decided_by_name: str | None = None
    decision_note: str | None = None
    decided_at: str | None = None
    qr_token: GatePassTokenResponse | None = None
    created_at: str
    updated_at: str


class GuardVerificationResponse(BaseModel):
    """Outcome of Guard gate token verification."""

    result: Literal["VALID", "USED", "EXPIRED", "INVALID", "REVOKED", "NOT_APPROVED"]
    valid: bool
    message: str
    gate_pass: GatePassResponse | None = None
    log_id: str
    timestamp: str


class GuardLogResponse(BaseModel):
    """Recorded guard scan log entry."""

    id: str
    token_preview: str
    gate_pass_id: str | None = None
    student_id: str | None = None
    student_name: str | None = None
    hostel: str | None = None
    guard_id: str
    guard_name: str
    result: str
    message: str
    timestamp: str
