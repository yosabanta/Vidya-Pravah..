"""Notice board publishing and audience-filtered reading routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.permissions import (
    Role,
)
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.notice import NoticeCreateRequest, NoticeResponse
from app.services.notice_service import NoticeService

router = APIRouter(prefix="/notices", tags=["Notices"])


@router.get("/", response_model=list[NoticeResponse])
def list_notices(
    category: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List notices visible to the authenticated user's role and hostel."""
    return NoticeService(repos).list_notices(current_user, category_filter=category)


@router.post("/", response_model=NoticeResponse, status_code=status.HTTP_201_CREATED)
def create_notice(
    payload: NoticeCreateRequest,
    author: dict[str, Any] = Depends(
        require_roles(
            Role.ADMIN,
            Role.WARDEN,
            Role.HOSTEL_FACULTY,
            Role.TEACHER,
            Role.LAB_ASSISTANT,
            Role.STAFF,
        )
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Publish a campus notice."""
    return NoticeService(repos).create_notice(author, payload)


@router.delete("/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notice(
    notice_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> None:
    """Delete a notice as its author or Administrator."""
    NoticeService(repos).delete_notice(current_user, notice_id)
