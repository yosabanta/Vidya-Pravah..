"""FastAPI dependencies for repository access, JWT validation, and role enforcement."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import Role, has_role
from app.core.security import decode_access_token
from app.repositories import RepositoryRegistry, get_repositories

bearer_scheme = HTTPBearer(auto_error=False)


def get_repos() -> RepositoryRegistry:
    """Provide the configured repository registry."""
    return get_repositories()


def get_token_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Validate Bearer JWT token and verify it has not been revoked via logout."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token", code="AUTH_REQUIRED")

    claims = decode_access_token(credentials.credentials)
    jti = claims.get("jti")
    if not jti or repos.token_blacklist.is_revoked(str(jti)):
        raise UnauthorizedError("Authentication token has been revoked", code="TOKEN_REVOKED")
    return claims


def get_current_user(
    claims: dict[str, Any] = Depends(get_token_claims),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Load the authenticated active user document from the repository."""
    user_id = claims.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject")

    user_doc = repos.users.get_by_id(str(user_id))
    if user_doc is None:
        raise UnauthorizedError("Authenticated user no longer exists", code="USER_NOT_FOUND")
    if user_doc.get("status", "active") != "active":
        raise ForbiddenError("Account is inactive", code="ACCOUNT_INACTIVE")
    return user_doc


def require_roles(*allowed_roles: Role) -> Callable[..., dict[str, Any]]:
    """Dependency factory enforcing that the authenticated user holds an allowed role."""

    def _checker(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if not has_role(current_user["role"], allowed_roles):
            raise ForbiddenError("You do not have permission to perform this action")
        return current_user

    return _checker
