"""Attendance sessions, Segno rotating QR tokens, biometric AES-256-GCM enrollment, and liveness schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text

AttendanceMode = Literal["BIOMETRIC_AND_QR", "QR_ONLY"]


class AttendanceSessionCreateRequest(BaseModel):
    """Teacher/Lab Assistant payload to start an attendance session."""

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(..., min_length=2, max_length=120)
    course_code: str = Field(..., min_length=2, max_length=32)
    department: str = Field(default="General", min_length=2, max_length=80)
    semester: str = Field(default="1", min_length=1, max_length=20)
    room: str | None = Field(default=None, max_length=40)
    token_ttl_seconds: int = Field(default=30, ge=10, le=300)
    assigned_to: str | None = Field(default=None, max_length=80)
    attendance_mode: AttendanceMode = "BIOMETRIC_AND_QR"
    allow_qr_fallback: bool = True

    @field_validator("subject", "course_code")
    @classmethod
    def _clean_fields(cls, v: str) -> str:
        return clean_text(v, 2, 120)


class AttendanceTokenResponse(BaseModel):
    """Short-lived rotating session token (raw token revealed only to authorized session conductors)."""

    id: str
    session_id: str
    token: str | None = None
    token_preview: str | None = None
    issued_at: str
    expires_at: str
    active: bool


class AttendanceSessionResponse(BaseModel):
    """Attendance session metadata plus current active token (hidden from students)."""

    id: str
    subject: str
    course_code: str
    department: str
    semester: str
    room: str | None = None
    created_by: str
    created_by_name: str
    assigned_to: str | None = None
    assigned_to_name: str | None = None
    attendance_mode: str = "BIOMETRIC_AND_QR"
    allow_qr_fallback: bool = True
    status: str
    token_ttl_seconds: int
    active_token: AttendanceTokenResponse | None = None
    present_count: int = 0
    created_at: str
    closed_at: str | None = None


class AttendanceQrResponse(BaseModel):
    """Segno-generated rotating classroom attendance QR image payload."""

    session_id: str
    token: str
    expires_at: str
    ttl_seconds: int
    qr_svg: str
    qr_data_uri: str


class AttendanceValidateTokenRequest(BaseModel):
    """Student token validation payload."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=6, max_length=256)


class AttendanceCheckInRequest(BaseModel):
    """Student attendance check-in payload using server-verified tokens/receipts only."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=6, max_length=256)
    verification_receipt_id: str | None = Field(default=None, max_length=100)


class ManualAttendanceMarkRequest(BaseModel):
    """Teacher/Lab Assistant/Admin authorized manual fallback marking."""

    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=3, max_length=80)
    note: str | None = Field(default=None, max_length=300)


class AttendanceRecordResponse(BaseModel):
    """Recorded attendance entry."""

    id: str
    session_id: str
    student_id: str
    student_name: str
    roll_number: str | None = None
    biometric_verified: bool
    liveness_passed: bool
    verification_method: str = "BIOMETRIC_LIVENESS_QR"
    confidence_score: float | None = None
    distance: float | None = None
    status: str
    marked_at: str


class BiometricConsentRequest(BaseModel):
    """Explicit informed consent update payload."""

    model_config = ConfigDict(extra="forbid")

    consent_given: bool
    consent_version: str = Field(default="v1.0", max_length=20)
    descriptor_version: str | None = Field(default="face-api-v1", max_length=40)
    model_name: str | None = Field(default="face_recognition_model", max_length=80)


class BiometricEnrollRequest(BaseModel):
    """Multi-sample 128-d face embedding enrollment payload (raw images never accepted)."""

    model_config = ConfigDict(extra="forbid")

    samples: list[list[float]] = Field(..., min_length=3, max_length=10)
    descriptor_version: str = Field(default="face-api-v1", max_length=40)
    model_name: str = Field(default="face_recognition_model", max_length=80)


class BiometricStatusResponse(BaseModel):
    """Sanitized biometric enrollment status (never exposes encrypted or raw embeddings)."""

    student_id: str
    consent_given: bool
    consent_version: str | None = None
    consent_timestamp: str | None = None
    enrollment_status: str
    sample_count: int = 0
    descriptor_version: str | None = None
    model_name: str | None = None
    updated_at: str | None = None
    deleted_at: str | None = None


class AdminBiometricSummaryItem(BaseModel):
    """Admin-only sanitized student biometric status entry (never exposes templates)."""

    student_id: str
    student_name: str
    roll_number: str | None = None
    consent_given: bool
    consent_version: str | None = None
    enrollment_status: str
    updated_at: str | None = None


class LivenessChallengeResponse(BaseModel):
    """Server-issued short-lived blink liveness challenge."""

    challenge_id: str
    required_blinks: int
    ear_threshold: float
    expires_at: str
    limitations_notice: str


class LivenessVerifyRequest(BaseModel):
    """Browser 68-landmark Eye Aspect Ratio telemetry for challenge verification."""

    model_config = ConfigDict(extra="forbid")

    challenge_id: str = Field(..., min_length=6, max_length=80)
    ear_samples: list[float] = Field(..., min_length=3, max_length=120)


class LivenessVerifyResponse(BaseModel):
    """Result of server-side blink EAR challenge verification."""

    challenge_id: str
    liveness_passed: bool
    message: str
    expires_at: str


class BiometricVerifyRequest(BaseModel):
    """Face embedding comparison request (derives student strictly from JWT, never request body)."""

    model_config = ConfigDict(extra="forbid")

    challenge_id: str = Field(..., min_length=6, max_length=80)
    descriptor: list[float] = Field(..., min_length=128, max_length=128)


class BiometricVerifyResponse(BaseModel):
    """Biometric verification outcome with single-use verification receipt when matched."""

    verified: bool
    distance: float
    cosine_similarity: float
    threshold: float
    message: str
    verification_receipt_id: str | None = None
    expires_at: str | None = None
