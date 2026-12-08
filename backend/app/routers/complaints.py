"""Complaint submission, assignment, status transitions, reopen, and SLA policy routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.complaint import (
    ComplaintAssignRequest,
    ComplaintCreateRequest,
    ComplaintReopenRequest,
    ComplaintResponse,
    ComplaintStatusUpdateRequest,
    SlaPoliciesUpdateRequest,
)
from app.services.complaint_service import ComplaintService

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.get("/sla-policies")
def get_sla_policies(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, int]:
    """Read complaint SLA thresholds in hours."""
    return ComplaintService(repos).get_sla_policies(current_user)


@router.put("/sla-policies")
def update_sla_policies(
    payload: SlaPoliciesUpdateRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, int]:
    """Admin-only update of SLA threshold policies."""
    return ComplaintService(repos).update_sla_policies(admin_user, payload)


@router.get("/", response_model=list[ComplaintResponse])
def list_complaints(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    hostel: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List complaints filtered by the caller's role and scope."""
    return ComplaintService(repos).list_complaints(
        current_user,
        status_filter=status_filter,
        category_filter=category,
        hostel_filter=hostel,
    )


@router.post("/", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Submit a new student complaint."""
    return ComplaintService(repos).create_complaint(student_user, payload)


@router.get("/{complaint_id}", response_model=ComplaintResponse)
def get_complaint(
    complaint_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Get complaint details with object-level permission check."""
    return ComplaintService(repos).get_complaint(current_user, complaint_id)


@router.post("/{complaint_id}/assign", response_model=ComplaintResponse)
def assign_complaint(
    complaint_id: str,
    payload: ComplaintAssignRequest,
    current_user: dict[str, Any] = Depends(
        require_roles(Role.ADMIN, Role.WARDEN, Role.HOSTEL_FACULTY)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Assign complaint to an authorized institutional handler."""
    return ComplaintService(repos).assign_complaint(current_user, complaint_id, payload)


@router.patch("/{complaint_id}/status", response_model=ComplaintResponse)
def update_complaint_status(
    complaint_id: str,
    payload: ComplaintStatusUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Update complaint lifecycle state."""
    return ComplaintService(repos).update_status(current_user, complaint_id, payload)


@router.post("/{complaint_id}/reopen", response_model=ComplaintResponse)
def reopen_complaint(
    complaint_id: str,
    payload: ComplaintReopenRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Reopen a resolved or closed complaint as its original Student creator."""
    return ComplaintService(repos).reopen_complaint(student_user, complaint_id, payload)
