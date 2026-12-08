"""Authentication routes: status, bootstrap-admin, student register, login, logout, me."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.dependencies import get_current_user, get_repos, get_token_claims
from app.repositories import RepositoryRegistry
from app.schemas.auth import (
    AuthStatusMessage,
    BootstrapAdminRequest,
    LoginRequest,
    RegisterStudentRequest,
    TokenResponse,
)
from app.schemas.user import UserPublic
from app.services.auth_service import AuthService, to_public_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/status")
def auth_status(repos: RepositoryRegistry = Depends(get_repos)) -> dict[str, bool]:
    """Check whether initial institutional Admin bootstrap has been completed."""
    service = AuthService(repos)
    return {"admin_exists": service.admin_exists()}


@router.post(
    "/bootstrap-admin",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def bootstrap_admin(
    payload: BootstrapAdminRequest,
    request: Request,
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Create the initial Admin account strictly when no Admin exists."""
    client_ip = request.client.host if request.client else "local"
    return AuthService(repos).bootstrap_admin(payload, client_ip=client_ip)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_student(
    payload: RegisterStudentRequest,
    request: Request,
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Public student registration (strictly enforces STUDENT role)."""
    client_ip = request.client.host if request.client else "local"
    return AuthService(repos).register_student(payload, client_ip=client_ip)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Authenticate any of the 8 approved roles and issue a JWT token."""
    client_ip = request.client.host if request.client else "local"
    return AuthService(repos).login(payload, client_ip=client_ip)


@router.post("/logout", response_model=AuthStatusMessage)
def logout(
    claims: dict[str, Any] = Depends(get_token_claims),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, str]:
    """Revoke current JWT token immediately."""
    AuthService(repos).logout(str(claims["jti"]), int(claims["exp"]))
    return {"message": "Signed out successfully"}


@router.get("/me", response_model=UserPublic)
def read_current_user(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return the authenticated user's public profile."""
    return to_public_user(current_user)
