"""Notice board request and response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.permissions import Role
from app.core.validators import clean_text, validate_optional_hostel

NoticeCategory = Literal["Academic", "Hostel", "Placement", "Events", "Urgent"]


class NoticeCreateRequest(BaseModel):
    """Staff/Faculty/Admin notice publishing payload."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    content: str = Field(..., min_length=5, max_length=4000)
    category: NoticeCategory = "Academic"
    target_roles: list[Role] = Field(default_factory=list)
    hostel: str | None = None
    pinned: bool = False

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return clean_text(v, 3, 160)

    @field_validator("content")
    @classmethod
    def _clean_content(cls, v: str) -> str:
        return clean_text(v, 5, 4000)

    @field_validator("hostel")
    @classmethod
    def _check_hostel(cls, v: str | None) -> str | None:
        return validate_optional_hostel(v)


class NoticeResponse(BaseModel):
    """Notice record returned to authorized readers."""

    id: str
    title: str
    content: str
    category: str
    target_roles: list[str]
    hostel: str | None = None
    pinned: bool
    created_by: str
    created_by_name: str
    created_by_role: str
    created_at: str
