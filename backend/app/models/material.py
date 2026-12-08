"""Academic material document model definition."""

from __future__ import annotations

from typing import TypedDict


class MaterialDocument(TypedDict, total=False):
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
