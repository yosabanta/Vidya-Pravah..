"""Help-a-Friend peer assistance and mock OTP verification routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.help_request import (
    HelpRequestCreateRequest,
    HelpRequestResponse,
    HelpRequestVerifyOtpRequest,
)
from app.services.help_service import HelpService

router = APIRouter(prefix="/help-a-friend", tags=["Help-a-Friend"])


@router.get("/", response_model=list[HelpRequestResponse])
def list_help_requests(
    current_user: dict[str, Any] = Depends(require_roles(Role.STUDENT, Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List student's own Help-a-Friend requests (or all requests for Admin)."""
    return HelpService(repos).list_requests(current_user)


@router.post("/", response_model=HelpRequestResponse, status_code=status.HTTP_201_CREATED)
def create_help_request(
    payload: HelpRequestCreateRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Create a Help-a-Friend request with a 6-digit mock OTP."""
    return HelpService(repos).create_request(student_user, payload)


@router.post("/{request_id}/verify", response_model=HelpRequestResponse)
def verify_help_otp(
    request_id: str,
    payload: HelpRequestVerifyOtpRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Verify the 6-digit mock OTP within expiry and max attempt constraints."""
    return HelpService(repos).verify_otp(student_user, request_id, payload)
