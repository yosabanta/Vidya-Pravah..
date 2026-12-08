"""Academic materials link sharing service (no binary file uploads)."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.permissions import MATERIAL_CREATOR_ROLES, Role
from app.core.security import utc_now
from app.repositories import RepositoryRegistry
from app.schemas.material import MaterialCreateRequest
from app.services.activity_helper import record_activity


class MaterialService:
    """Manages verified external learning material links."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def list_materials(
        self,
        subject: str | None = None,
        semester: str | None = None,
        department: str | None = None,
    ) -> list[dict[str, Any]]:
        subj_low = subject.strip().lower() if subject else None
        dept_low = department.strip().lower() if department else None
        sem_clean = semester.strip() if semester else None

        return self.repos.materials.find_many(
            predicate=lambda m: (
                (not subj_low or subj_low in m.get("subject", "").lower())
                and (not dept_low or dept_low in m.get("department", "").lower())
                and (not sem_clean or str(m.get("semester", "")) == sem_clean)
            ),
            sort_key="created_at",
            reverse=True,
        )

    def create_material(
        self, actor: dict[str, Any], payload: MaterialCreateRequest
    ) -> dict[str, Any]:
        if actor["role"] not in {r.value for r in MATERIAL_CREATOR_ROLES}:
            raise ForbiddenError("Only Teachers, Lab Assistants, or Admins can publish materials")

        doc = self.repos.materials.insert(
            {
                "title": payload.title,
                "subject": payload.subject,
                "semester": payload.semester,
                "department": payload.department,
                "description": payload.description,
                "resource_type": payload.resource_type,
                "external_url": payload.external_url,
                "created_by": actor["id"],
                "created_by_name": actor["name"],
                "created_by_role": actor["role"],
                "created_at": utc_now().isoformat(),
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="PUBLISH_MATERIAL",
            module="materials",
            summary=f"Shared material '{doc['title']}' ({doc['subject']})",
            target_id=doc["id"],
        )
        return doc

    def delete_material(self, actor: dict[str, Any], material_id: str) -> None:
        doc = self.repos.materials.get_by_id(material_id)
        if doc is None:
            raise NotFoundError("Material not found")
        if actor["role"] != Role.ADMIN.value and doc.get("created_by") != actor["id"]:
            raise ForbiddenError("Only the author or an Administrator can delete this material")
        self.repos.materials.delete_by_id(material_id)
