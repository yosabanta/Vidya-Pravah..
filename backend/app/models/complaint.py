"""Complaint document model definition."""

from __future__ import annotations

from typing import Any, TypedDict


class ComplaintDocument(TypedDict, total=False):
    id: str
    title: str
    description: str
    category: str
    priority: str
    scope: str
    hostel: str | None
    location: str | None
    status: str
    created_by: str
    created_by_name: str
    assigned_to: str | None
    assigned_to_name: str | None
    sla_hours: int
    sla_deadline: str
    resolution_notes: str | None
    history: list[dict[str, Any]]
    created_at: str
    updated_at: str
    resolved_at: str | None
