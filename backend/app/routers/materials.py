"""Academic study materials external link routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.material import MaterialCreateRequest, MaterialResponse
from app.services.material_service import MaterialService

router = APIRouter(prefix="/materials", tags=["Academic Materials"])


@router.get("/", response_model=list[MaterialResponse])
def list_materials(
    subject: str | None = Query(default=None),
    semester: str | None = Query(default=None),
    department: str | None = Query(default=None),
    _: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    """List external learning resources filtered by subject, semester, or department."""
    return MaterialService(repos).list_materials(
        subject=subject, semester=semester, department=department
    )


@router.post("/", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
def create_material(
    payload: MaterialCreateRequest,
    author: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    """Publish a verified external learning resource link."""
    return MaterialService(repos).create_material(author, payload)


@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(
    material_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> None:
    """Delete a material entry as its author or Administrator."""
    MaterialService(repos).delete_material(current_user, material_id)
