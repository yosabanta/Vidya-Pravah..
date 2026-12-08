"""Role-scoped live dashboards, notifications, and personal activity routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.dependencies import get_current_user, get_repos
from app.repositories import RepositoryRegistry
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboards", tags=["Dashboards & Activity"])


@router.get("/summary")
def get_dashboard_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Return live role-scoped summary counts computed from current repository records."""
    return DashboardService(repos).get_summary(current_user)


@router.get("/notifications")
def list_notifications(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """Return in-app notifications belonging to the authenticated user."""
    return DashboardService(repos).list_notifications(current_user)


@router.post("/notifications/read-all")
def mark_notifications_read(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, int]:
    """Mark all notifications for the current user as read."""
    return DashboardService(repos).mark_all_notifications_read(current_user)


@router.get("/activity")
def list_activity(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """Return personal audit/activity entries for the authenticated user."""
    return DashboardService(repos).list_activity(current_user)
