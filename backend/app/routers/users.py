"""User directory and Admin role provisioning routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.user import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    UserPublic,
    UserSelfUpdateRequest,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/", response_model=list[UserPublic])
def list_users(
    role: str | None = Query(default=None),
    hostel: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List users within the caller's authorization scope."""
    return UserService(repos).list_users(current_user, role_filter=role, hostel_filter=hostel)


@router.get("/handlers")
def list_handlers(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List institutional personnel eligible to handle assigned complaints."""
    return UserService(repos).list_complaint_handlers(current_user)


@router.post("/", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Admin-only creation of institutional accounts across all 8 roles."""
    return UserService(repos).create_user(admin_user, payload)


@router.patch("/me", response_model=UserPublic)
def update_my_profile(
    payload: UserSelfUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Update safe self profile attributes without altering role or status."""
    return UserService(repos).update_self(current_user, payload)


@router.get("/{user_id}", response_model=UserPublic)
def get_user(
    user_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Retrieve a user profile within authorization scope."""
    return UserService(repos).get_user(current_user, user_id)


@router.patch("/{user_id}", response_model=UserPublic)
def admin_update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Admin-only update of user role, status, or hostel assignment."""
    return UserService(repos).update_user_by_admin(admin_user, user_id, payload)
