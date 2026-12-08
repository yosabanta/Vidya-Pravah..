"""Complaint management and SLA schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text, validate_optional_hostel

ComplaintCategory = Literal["Maintenance", "Cleanliness", "IT", "Academic", "Food", "General"]
ComplaintPriority = Literal["Low", "Medium", "High", "Urgent"]
ComplaintScope = Literal["Campus", "Hostel"]
ComplaintStatus = Literal[
    "Pending", "Assigned", "In Progress", "Resolved", "Closed", "Reopened", "Overdue"
]


class ComplaintCreateRequest(BaseModel):
    """Student complaint submission payload."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(..., min_length=5, max_length=3000)
    category: ComplaintCategory
    priority: ComplaintPriority = "Medium"
    scope: ComplaintScope = "Campus"
    hostel: str | None = None
    location: str | None = Field(default=None, max_length=120)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return clean_text(v, 3, 160)

    @field_validator("description")
    @classmethod
    def _clean_desc(cls, v: str) -> str:
        return clean_text(v, 5, 3000)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)


class ComplaintAssignRequest(BaseModel):
    """Assign complaint to a valid staff/faculty handler."""

    model_config = ConfigDict(extra="forbid")

    assigned_to: str = Field(..., min_length=3, max_length=80)
    note: str | None = Field(default=None, max_length=500)


class ComplaintStatusUpdateRequest(BaseModel):
    """Status transition request by assigned handler or Admin/Warden."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["Assigned", "In Progress", "Resolved", "Closed"]
    note: str | None = Field(default=None, max_length=1000)


class ComplaintReopenRequest(BaseModel):
    """Reopen request by the student who filed a resolved/closed complaint."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        return clean_text(v, 3, 500)


class SlaPoliciesUpdateRequest(BaseModel):
    """Admin SLA threshold update keyed by complaint category."""

    model_config = ConfigDict(extra="forbid")

    policies: dict[ComplaintCategory, int]

    @field_validator("policies")
    @classmethod
    def _validate_hours(cls, v: dict[ComplaintCategory, int]) -> dict[ComplaintCategory, int]:
        for cat, hours in v.items():
            if hours < 1 or hours > 720:
                raise ValueError(f"SLA hours for {cat} must be between 1 and 720")
        return v


class ComplaintResponse(BaseModel):
    """Full complaint detail returned by API."""

    id: str
    title: str
    description: str
    category: str
    priority: str
    scope: str
    hostel: str | None = None
    location: str | None = None
    status: str
    effective_status: str
    is_overdue: bool
    created_by: str
    created_by_name: str
    assigned_to: str | None = None
    assigned_to_name: str | None = None
    sla_hours: int
    sla_deadline: str
    resolution_notes: str | None = None
    history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str
    updated_at: str
    resolved_at: str | None = None
