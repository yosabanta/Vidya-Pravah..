"""Academic resource sharing schemas (external links only, no binary file storage)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text, validate_http_url

ResourceType = Literal["PDF", "Slides", "Notes", "Video", "Link"]


class MaterialCreateRequest(BaseModel):
    """Teacher/Lab Assistant/Admin payload for sharing an external academic link."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    subject: str = Field(..., min_length=2, max_length=100)
    semester: str = Field(default="1", min_length=1, max_length=20)
    department: str = Field(default="General", min_length=2, max_length=80)
    description: str = Field(default="", max_length=1500)
    resource_type: ResourceType = "Link"
    external_url: str

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return clean_text(v, 3, 160)

    @field_validator("subject")
    @classmethod
    def _clean_subject(cls, v: str) -> str:
        return clean_text(v, 2, 100)

    @field_validator("external_url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        return validate_http_url(v)


class MaterialResponse(BaseModel):
    """Academic material link record."""

    id: str
    title: str
    subject: str
    semester: str
    department: str
    description: str
    resource_type: str
    external_url: str
    created_by: str
    created_by_name: str
    created_by_role: str
    created_at: str
