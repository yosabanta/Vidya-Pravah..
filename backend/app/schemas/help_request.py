"""Help-a-Friend mock OTP verification schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text

HelpType = Literal["Parcel", "Gate Pass Assistance", "Books", "Medical", "Other"]


class HelpRequestCreateRequest(BaseModel):
    """Student payload to create a peer assistance request with mock OTP generation."""

    model_config = ConfigDict(extra="forbid")

    friend_name: str = Field(..., min_length=2, max_length=100)
    friend_identifier: str = Field(..., min_length=2, max_length=120)
    help_type: HelpType = "Parcel"
    details: str = Field(..., min_length=3, max_length=1000)

    @field_validator("friend_name", "friend_identifier", "details")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        return clean_text(v, 2, 1000)


class HelpRequestVerifyOtpRequest(BaseModel):
    """6-digit OTP verification payload."""

    model_config = ConfigDict(extra="forbid")

    otp: str = Field(..., pattern=r"^\d{6}$")


class HelpRequestResponse(BaseModel):
    """Help-a-Friend request response (never exposes stored OTP hash)."""

    id: str
    requester_id: str
    requester_name: str
    requester_roll: str | None = None
    friend_name: str
    friend_identifier: str
    help_type: str
    details: str
    status: str
    attempts: int
    max_attempts: int
    otp_expires_at: str
    verified_at: str | None = None
    created_at: str
    mock_otp_preview: str | None = None
