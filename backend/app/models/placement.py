"""Placement role, skill, and course document models."""

from __future__ import annotations

from typing import Any, TypedDict


class PlacementRoleDocument(TypedDict, total=False):
    id: str
    title: str
    company: str
    package_lpa: float | None
    min_cgpa: float
    required_skills: list[dict[str, Any]]
    description: str
    status: str
    created_by: str
    created_at: str
    updated_at: str


class SkillDocument(TypedDict, total=False):
    id: str
    name: str
    category: str
    description: str
    created_at: str


class CourseDocument(TypedDict, total=False):
    id: str
    title: str
    provider: str
    url: str
    duration_hours: int
    skill_ids: list[str]
    difficulty: str
    description: str
    created_at: str
