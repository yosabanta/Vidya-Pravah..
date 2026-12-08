"""Role definitions and authorization permission helpers for VidyaPravah."""

from __future__ import annotations

from enum import Enum
from typing import Iterable


class Role(str, Enum):
    """Exactly eight PRD-approved application roles."""

    STUDENT = "STUDENT"
    ADMIN = "ADMIN"
    WARDEN = "WARDEN"
    HOSTEL_FACULTY = "HOSTEL_FACULTY"
    TEACHER = "TEACHER"
    LAB_ASSISTANT = "LAB_ASSISTANT"
    STAFF = "STAFF"
    GUARD = "GUARD"


ALL_ROLES: tuple[Role, ...] = tuple(Role)

COMPLAINT_ASSIGNEE_ROLES: frozenset[Role] = frozenset(
    {
        Role.ADMIN,
        Role.WARDEN,
        Role.HOSTEL_FACULTY,
        Role.TEACHER,
        Role.LAB_ASSISTANT,
        Role.STAFF,
    }
)

COMPLAINT_HANDLER_ROLES: frozenset[Role] = frozenset(
    {
        Role.ADMIN,
        Role.WARDEN,
        Role.HOSTEL_FACULTY,
        Role.TEACHER,
        Role.LAB_ASSISTANT,
        Role.STAFF,
    }
)

GATEPASS_DECIDER_ROLES: frozenset[Role] = frozenset({Role.WARDEN, Role.HOSTEL_FACULTY, Role.ADMIN})

ATTENDANCE_CONDUCTOR_ROLES: frozenset[Role] = frozenset(
    {Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN}
)

NOTICE_CREATOR_ROLES: frozenset[Role] = frozenset(
    {
        Role.ADMIN,
        Role.WARDEN,
        Role.HOSTEL_FACULTY,
        Role.TEACHER,
        Role.LAB_ASSISTANT,
        Role.STAFF,
    }
)

MATERIAL_CREATOR_ROLES: frozenset[Role] = frozenset(
    {Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN}
)

HOSTEL_SCOPE_ROLES: frozenset[Role] = frozenset({Role.WARDEN, Role.HOSTEL_FACULTY})


def has_role(user_role: str | Role, allowed_roles: Iterable[str | Role]) -> bool:
    """Return True if user_role matches any role in allowed_roles."""
    normalized = user_role.value if isinstance(user_role, Role) else str(user_role)
    allowed_set = {r.value if isinstance(r, Role) else str(r) for r in allowed_roles}
    return normalized in allowed_set
