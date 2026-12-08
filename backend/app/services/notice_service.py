"""Role-targeted and hostel-targeted notice publishing service."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.permissions import NOTICE_CREATOR_ROLES, Role
from app.core.security import utc_now
from app.repositories import RepositoryRegistry
from app.schemas.notice import NoticeCreateRequest
from app.services.activity_helper import record_activity


class NoticeService:
    """Manages campus notices with role and hostel audience filtering."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def _is_visible_to_user(self, actor: dict[str, Any], notice: dict[str, Any]) -> bool:
        if actor["role"] == Role.ADMIN.value or notice.get("created_by") == actor["id"]:
            return True
        target_roles = notice.get("target_roles") or []
        if target_roles and actor["role"] not in target_roles:
            return False
        hostel = notice.get("hostel")
        if hostel and actor.get("hostel") != hostel:
            return False
        return True

    def list_notices(
        self, actor: dict[str, Any], category_filter: str | None = None
    ) -> list[dict[str, Any]]:
        docs = self.repos.notices.find_many(
            predicate=lambda n: (
                self._is_visible_to_user(actor, n)
                and (not category_filter or n.get("category") == category_filter)
            ),
            sort_key="created_at",
            reverse=True,
        )
        docs.sort(key=lambda n: bool(n.get("pinned")), reverse=True)
        return docs

    def create_notice(self, actor: dict[str, Any], payload: NoticeCreateRequest) -> dict[str, Any]:
        if actor["role"] not in {r.value for r in NOTICE_CREATOR_ROLES}:
            raise ForbiddenError("You do not have permission to publish campus notices")

        doc = self.repos.notices.insert(
            {
                "title": payload.title,
                "content": payload.content,
                "category": payload.category,
                "target_roles": [r.value for r in payload.target_roles],
                "hostel": payload.hostel,
                "pinned": payload.pinned,
                "created_by": actor["id"],
                "created_by_name": actor["name"],
                "created_by_role": actor["role"],
                "created_at": utc_now().isoformat(),
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="PUBLISH_NOTICE",
            module="notices",
            summary=f"Published notice '{doc['title']}'",
            target_id=doc["id"],
        )
        return doc

    def delete_notice(self, actor: dict[str, Any], notice_id: str) -> None:
        doc = self.repos.notices.get_by_id(notice_id)
        if doc is None:
            raise NotFoundError("Notice not found")
        if actor["role"] != Role.ADMIN.value and doc.get("created_by") != actor["id"]:
            raise ForbiddenError("Only the author or an Administrator can delete this notice")
        self.repos.notices.delete_by_id(notice_id)
