"""User management and role-scoped directory service."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import COMPLAINT_ASSIGNEE_ROLES, HOSTEL_SCOPE_ROLES, Role
from app.core.security import hash_password, utc_now
from app.core.validators import normalize_email, validate_password_strength
from app.repositories import RepositoryRegistry
from app.schemas.user import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    UserSelfUpdateRequest,
)
from app.services.activity_helper import record_activity
from app.services.auth_service import to_public_user


class UserService:
    """Manages user profiles, Admin role provisioning, and scoped directory lookups."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def create_user(self, actor: dict[str, Any], payload: AdminCreateUserRequest) -> dict[str, Any]:
        """Admin-only creation of any of the 8 approved institutional roles."""
        if actor["role"] != Role.ADMIN.value:
            raise ForbiddenError("Only Administrators can create institutional accounts")

        email = normalize_email(payload.email)
        validate_password_strength(payload.password)

        if self.repos.users.find_one(filters={"email": email}) is not None:
            raise ConflictError("An account with this email already exists")

        if payload.role in {Role.WARDEN, Role.HOSTEL_FACULTY} and not payload.hostel:
            raise ValueError("Hostel ('H1' or 'H2') is required for Warden and Hostel Faculty roles")

        now = utc_now().isoformat()
        doc = self.repos.users.insert(
            {
                "name": payload.name,
                "email": email,
                "password_hash": hash_password(payload.password),
                "role": payload.role.value,
                "status": "active",
                "hostel": payload.hostel,
                "room_number": payload.room_number,
                "roll_number": payload.roll_number.strip().upper() if payload.roll_number else None,
                "registration_number": payload.registration_number,
                "employee_id": payload.employee_id,
                "department": payload.department,
                "semester": payload.semester,
                "cgpa": payload.cgpa,
                "phone": payload.phone,
                "skills": [],
                "completed_courses": [],
                "biometric_enrolled": False,
                "biometric_consent": False,
                "created_at": now,
                "updated_at": now,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="CREATE_USER",
            module="users",
            summary=f"Created {doc['role']} account for {doc['email']}",
            target_id=doc["id"],
        )
        return to_public_user(doc)

    def list_users(
        self,
        actor: dict[str, Any],
        role_filter: str | None = None,
        hostel_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        """List users strictly according to actor authorization scope."""
        actor_role = actor["role"]
        if actor_role == Role.ADMIN.value:
            docs = self.repos.users.find_many(
                predicate=lambda u: (
                    (not role_filter or u.get("role") == role_filter)
                    and (not hostel_filter or u.get("hostel") == hostel_filter)
                ),
                sort_key="created_at",
                reverse=True,
            )
            return [to_public_user(u) for u in docs]

        if actor_role in {r.value for r in HOSTEL_SCOPE_ROLES}:
            actor_hostel = actor.get("hostel")
            if not actor_hostel:
                return []
            docs = self.repos.users.find_many(
                predicate=lambda u: (
                    u.get("hostel") == actor_hostel
                    and (not role_filter or u.get("role") == role_filter)
                ),
                sort_key="created_at",
                reverse=True,
            )
            return [to_public_user(u) for u in docs]

        raise ForbiddenError("You do not have permission to list campus users")

    def list_complaint_handlers(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        """Return minimal handler directory for Admin/Warden/Hostel Faculty complaint assignment."""
        if actor["role"] not in {
            Role.ADMIN.value,
            Role.WARDEN.value,
            Role.HOSTEL_FACULTY.value,
        }:
            raise ForbiddenError("Insufficient permissions to view complaint handlers")

        allowed_handler_roles = {r.value for r in COMPLAINT_ASSIGNEE_ROLES}
        docs = self.repos.users.find_many(
            predicate=lambda u: (
                u.get("role") in allowed_handler_roles and u.get("status", "active") == "active"
            ),
            sort_key="name",
        )
        return [
            {
                "id": u["id"],
                "name": u["name"],
                "role": u["role"],
                "hostel": u.get("hostel"),
                "department": u.get("department"),
            }
            for u in docs
        ]

    def get_user(self, actor: dict[str, Any], target_user_id: str) -> dict[str, Any]:
        """Return a user profile if actor is self, Admin, or scoped hostel Warden/Faculty."""
        doc = self.repos.users.get_by_id(target_user_id)
        if doc is None:
            raise NotFoundError("User not found")

        if actor["id"] == target_user_id or actor["role"] == Role.ADMIN.value:
            return to_public_user(doc)

        if actor["role"] in {r.value for r in HOSTEL_SCOPE_ROLES}:
            if actor.get("hostel") and doc.get("hostel") == actor.get("hostel"):
                return to_public_user(doc)

        raise ForbiddenError("Access denied to this user profile")

    def update_self(self, actor: dict[str, Any], payload: UserSelfUpdateRequest) -> dict[str, Any]:
        """Allow safe self profile updates without role/status/email tampering."""
        updates = payload.model_dump(exclude_none=True)
        if not updates:
            return to_public_user(actor)
        updates["updated_at"] = utc_now().isoformat()
        updated = self.repos.users.update_by_id(actor["id"], updates)
        if updated is None:
            raise NotFoundError("User not found")
        return to_public_user(updated)

    def update_user_by_admin(
        self, actor: dict[str, Any], target_user_id: str, payload: AdminUpdateUserRequest
    ) -> dict[str, Any]:
        """Admin-only update of role, status, hostel, or institutional attributes."""
        if actor["role"] != Role.ADMIN.value:
            raise ForbiddenError("Only Administrators can modify institutional user accounts")

        existing = self.repos.users.get_by_id(target_user_id)
        if existing is None:
            raise NotFoundError("User not found")

        updates = payload.model_dump(exclude_none=True)
        if "role" in updates and isinstance(updates["role"], Role):
            updates["role"] = updates["role"].value
        if "roll_number" in updates and updates["roll_number"]:
            updates["roll_number"] = updates["roll_number"].strip().upper()
        if not updates:
            return to_public_user(existing)

        updates["updated_at"] = utc_now().isoformat()
        updated = self.repos.users.update_by_id(target_user_id, updates)
        if updated is None:
            raise NotFoundError("User not found")

        record_activity(
            self.repos,
            actor["id"],
            action="UPDATE_USER",
            module="users",
            summary=f"Updated account {updated['email']}",
            target_id=target_user_id,
        )
        return to_public_user(updated)
