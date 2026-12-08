"""Gate pass request, hostel approval, revocation, Segno QR, single-use verification, and guard logs routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.gatepass import (
    GatePassCreateRequest,
    GatePassDecisionRequest,
    GatePassQrSvgResponse,
    GatePassResponse,
    GatePassRevokeRequest,
    GatePassVerifyRequest,
    GuardLogResponse,
    GuardVerificationResponse,
)
from app.services.gatepass_service import GatePassService

router = APIRouter(prefix="/gatepasses", tags=["Gate Passes"])


@router.post("/verify", response_model=GuardVerificationResponse)
def verify_gate_pass_token(
    payload: GatePassVerifyRequest,
    actor: dict[str, Any] = Depends(require_roles(Role.GUARD, Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Single-use atomic verification of an approved gate pass QR token by Guard or Admin."""
    return GatePassService(repos).verify_token(actor, payload)


@router.get("/logs", response_model=list[GuardLogResponse])
def list_guard_logs(
    current_user: dict[str, Any] = Depends(
        require_roles(Role.GUARD, Role.ADMIN, Role.WARDEN, Role.HOSTEL_FACULTY)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """Retrieve gate verification scan logs within role/hostel scope."""
    return GatePassService(repos).list_guard_logs(current_user)


@router.get("/", response_model=list[GatePassResponse])
def list_gate_passes(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List gate passes visible to the caller."""
    return GatePassService(repos).list_passes(current_user, status_filter=status_filter)


@router.post("/", response_model=GatePassResponse, status_code=status.HTTP_201_CREATED)
def create_gate_pass(
    payload: GatePassCreateRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Submit a new student hostel gate pass application."""
    return GatePassService(repos).create_pass(student_user, payload)


@router.get("/{pass_id}", response_model=GatePassResponse)
def get_gate_pass(
    pass_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Fetch a gate pass with object-level hostel/student access control."""
    return GatePassService(repos).get_pass(current_user, pass_id)


@router.get("/{pass_id}/qr", response_model=GatePassQrSvgResponse)
def get_gate_pass_qr(
    pass_id: str,
    image_format: str = Query(default="json", pattern="^(json|svg)$"),
    current_user: dict[str, Any] = Depends(
        require_roles(Role.STUDENT, Role.WARDEN, Role.HOSTEL_FACULTY, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> Any:
    """Return Segno-generated QR image (JSON with SVG/data URI, or raw image/svg+xml)."""
    qr_data = GatePassService(repos).get_pass_qr_image(current_user, pass_id)
    if image_format == "svg":
        return Response(content=qr_data["qr_svg"], media_type="image/svg+xml")
    return qr_data


@router.post("/{pass_id}/decide", response_model=GatePassResponse)
def decide_gate_pass(
    pass_id: str,
    payload: GatePassDecisionRequest,
    current_user: dict[str, Any] = Depends(
        require_roles(Role.WARDEN, Role.HOSTEL_FACULTY, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Approve or reject a gate pass (Warden/Hostel Faculty strictly isolated to own hostel)."""
    return GatePassService(repos).decide_pass(current_user, pass_id, payload)


@router.post("/{pass_id}/revoke", response_model=GatePassResponse)
def revoke_gate_pass(
    pass_id: str,
    payload: GatePassRevokeRequest,
    current_user: dict[str, Any] = Depends(
        require_roles(Role.WARDEN, Role.HOSTEL_FACULTY, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Revoke an approved gate pass QR immediately."""
    return GatePassService(repos).revoke_pass(current_user, pass_id, payload)
