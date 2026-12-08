"""Placement roles, skills, courses, and deterministic readiness routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.placement import (
    CourseCreateRequest,
    CourseResponse,
    PlacementRoleCreateRequest,
    PlacementRoleResponse,
    ReadinessSummaryResponse,
    SkillCreateRequest,
    SkillResponse,
    StudentSkillsUpdateRequest,
)
from app.services.placement_service import PlacementService

router = APIRouter(prefix="/placement", tags=["Placement"])


@router.get("/roles", response_model=list[PlacementRoleResponse])
def list_roles(
    _: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return PlacementService(repos).list_roles()


@router.post(
    "/roles", response_model=PlacementRoleResponse, status_code=status.HTTP_201_CREATED
)
def create_role(
    payload: PlacementRoleCreateRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).create_role(admin_user, payload)


@router.put("/roles/{role_id}", response_model=PlacementRoleResponse)
def update_role(
    role_id: str,
    payload: PlacementRoleCreateRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).update_role(admin_user, role_id, payload)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(
    role_id: str,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> None:
    PlacementService(repos).delete_role(admin_user, role_id)


@router.get("/skills", response_model=list[SkillResponse])
def list_skills(
    _: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return PlacementService(repos).list_skills()


@router.post("/skills", response_model=SkillResponse, status_code=status.HTTP_201_CREATED)
def create_skill(
    payload: SkillCreateRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).create_skill(admin_user, payload)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(
    skill_id: str,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> None:
    PlacementService(repos).delete_skill(admin_user, skill_id)


@router.get("/courses", response_model=list[CourseResponse])
def list_courses(
    _: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return PlacementService(repos).list_courses()


@router.post("/courses", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreateRequest,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).create_course(admin_user, payload)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: str,
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> None:
    PlacementService(repos).delete_course(admin_user, course_id)


@router.put("/student-skills", response_model=ReadinessSummaryResponse)
def update_student_skills(
    payload: StudentSkillsUpdateRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).update_student_skills(student_user, payload)


@router.get("/readiness", response_model=ReadinessSummaryResponse)
def get_readiness(
    student_id: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(require_roles(Role.STUDENT, Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return PlacementService(repos).compute_readiness(current_user, student_id=student_id)
