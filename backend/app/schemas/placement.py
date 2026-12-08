"""Placement readiness, skills, roles, and course catalog schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import clean_text, validate_http_url


class RoleSkillRequirement(BaseModel):
    """Weighted skill requirement inside a placement role."""

    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(..., min_length=1, max_length=80)
    skill_name: str | None = None
    weight: float = Field(default=1.0, gt=0.0, le=100.0)


class PlacementRoleCreateRequest(BaseModel):
    """Admin payload to create or update a target placement role."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=120)
    company: str = Field(..., min_length=2, max_length=120)
    package_lpa: float | None = Field(default=None, ge=0.0, le=500.0)
    min_cgpa: float = Field(default=0.0, ge=0.0, le=10.0)
    required_skills: list[RoleSkillRequirement] = Field(..., min_length=1)
    description: str = Field(default="", max_length=2000)
    status: Literal["Active", "Closed"] = "Active"

    @field_validator("title", "company")
    @classmethod
    def _clean_text_fields(cls, v: str) -> str:
        return clean_text(v, 2, 120)


class PlacementRoleResponse(BaseModel):
    """Placement role detail."""

    id: str
    title: str
    company: str
    package_lpa: float | None = None
    min_cgpa: float
    required_skills: list[RoleSkillRequirement]
    description: str
    status: str
    created_by: str
    created_at: str
    updated_at: str


class SkillCreateRequest(BaseModel):
    """Admin payload to create or update a skill definition."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=80)
    category: str = Field(default="Programming", min_length=2, max_length=60)
    description: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return clean_text(v, 1, 80)


class SkillResponse(BaseModel):
    """Skill catalog record."""

    id: str
    name: str
    category: str
    description: str
    created_at: str


class CourseCreateRequest(BaseModel):
    """Admin payload to add or update a recommended learning course."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=160)
    provider: str = Field(..., min_length=2, max_length=80)
    url: str
    duration_hours: int = Field(default=10, ge=1, le=2000)
    skill_ids: list[str] = Field(default_factory=list)
    difficulty: Literal["Beginner", "Intermediate", "Advanced"] = "Intermediate"
    description: str = Field(default="", max_length=1000)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        return validate_http_url(v)


class CourseResponse(BaseModel):
    """Course catalog record."""

    id: str
    title: str
    provider: str
    url: str
    duration_hours: int
    skill_ids: list[str]
    difficulty: str
    description: str
    created_at: str


class StudentSkillsUpdateRequest(BaseModel):
    """Student payload to update their self-reported skills and CGPA."""

    model_config = ConfigDict(extra="forbid")

    skills: list[str] = Field(default_factory=list)
    completed_courses: list[str] | None = None
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)


class ReadinessRoleBreakdown(BaseModel):
    """Readiness evaluation for a single placement role (skill formula separate from CGPA)."""

    role_id: str
    title: str
    company: str
    package_lpa: float | None = None
    readiness_percent: float
    matched_weight: float
    total_weight: float
    matched_skills: list[str]
    missing_skills: list[str]
    min_cgpa: float
    student_cgpa: float | None = None
    cgpa_eligible: bool
    recommended_courses: list[CourseResponse]


class ReadinessSummaryResponse(BaseModel):
    """Student placement readiness summary across all active roles."""

    student_id: str
    student_cgpa: float | None = None
    student_skills: list[str]
    roles: list[ReadinessRoleBreakdown]
