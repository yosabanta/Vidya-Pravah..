"""Notice document model definition."""

from __future__ import annotations

from typing import TypedDict


class NoticeDocument(TypedDict, total=False):
    id: str
    title: str
    content: str
    category: str
    target_roles: list[str]
    hostel: str | None
    pinned: bool
    created_by: str
    created_by_name: str
    created_by_role: str
    created_at: str
