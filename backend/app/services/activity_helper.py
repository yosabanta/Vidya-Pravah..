"""Shared helper for recording user notifications and activity trail events."""

from __future__ import annotations

from app.core.security import utc_now
from app.repositories import RepositoryRegistry


def record_activity(
    repos: RepositoryRegistry,
    user_id: str,
    action: str,
    module: str,
    summary: str,
    target_id: str | None = None,
) -> None:
    """Append an audit/activity entry for a user."""
    repos.activity_logs.insert(
        {
            "user_id": user_id,
            "action": action,
            "module": module,
            "summary": summary,
            "target_id": target_id,
            "timestamp": utc_now().isoformat(),
        }
    )


def create_notification(
    repos: RepositoryRegistry,
    user_id: str,
    title: str,
    message: str,
    module: str,
    target_id: str | None = None,
) -> None:
    """Create an in-app notification for a target user."""
    repos.notifications.insert(
        {
            "user_id": user_id,
            "title": title,
            "message": message,
            "module": module,
            "target_id": target_id,
            "read": False,
            "created_at": utc_now().isoformat(),
        }
    )
