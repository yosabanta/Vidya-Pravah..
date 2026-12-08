"""Complaint submission, assignment, SLA monitoring, and reopen service."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import COMPLAINT_ASSIGNEE_ROLES, HOSTEL_SCOPE_ROLES, Role
from app.core.security import utc_now
from app.repositories import RepositoryRegistry
from app.schemas.complaint import (
    ComplaintAssignRequest,
    ComplaintCreateRequest,
    ComplaintReopenRequest,
    ComplaintStatusUpdateRequest,
    SlaPoliciesUpdateRequest,
)
from app.services.activity_helper import create_notification, record_activity


def enrich_complaint(doc: dict[str, Any]) -> dict[str, Any]:
    """Attach computed SLA overdue status without mutating stored history."""
    status = doc.get("status", "Pending")
    is_closed = status in {"Resolved", "Closed"}
    is_overdue = False
    if not is_closed:
        deadline_raw = doc.get("sla_deadline")
        if deadline_raw:
            try:
                deadline = datetime.fromisoformat(deadline_raw)
                is_overdue = utc_now() > deadline
            except ValueError:
                is_overdue = False
    enriched = dict(doc)
    enriched["is_overdue"] = is_overdue
    enriched["effective_status"] = "Overdue" if is_overdue else status
    return enriched


class ComplaintService:
    """Enforces complaint lifecycle, hostel isolation, assignee validation, and SLA tracking."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def _can_view(self, actor: dict[str, Any], doc: dict[str, Any]) -> bool:
        role = actor["role"]
        if role == Role.ADMIN.value:
            return True
        if role == Role.STUDENT.value:
            return doc.get("created_by") == actor["id"]
        if role in {r.value for r in HOSTEL_SCOPE_ROLES}:
            actor_hostel = actor.get("hostel")
            return (
                (doc.get("scope") == "Hostel" and doc.get("hostel") == actor_hostel)
                or doc.get("assigned_to") == actor["id"]
            )
        if role in {Role.TEACHER.value, Role.LAB_ASSISTANT.value, Role.STAFF.value}:
            return doc.get("assigned_to") == actor["id"]
        return False

    def create_complaint(
        self, actor: dict[str, Any], payload: ComplaintCreateRequest
    ) -> dict[str, Any]:
        """Allow an authenticated Student to submit a campus or hostel complaint."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may file complaints")

        hostel = payload.hostel
        if payload.scope == "Hostel":
            hostel = hostel or actor.get("hostel")
            if not hostel:
                raise ValueError("Hostel ('H1' or 'H2') is required for Hostel complaints")

        sla_hours = self.repos.get_sla_policies().get(payload.category, 48)
        now = utc_now()
        deadline = now + timedelta(hours=sla_hours)

        history_entry = {
            "action": "Created",
            "actor_id": actor["id"],
            "actor_name": actor["name"],
            "actor_role": actor["role"],
            "status": "Pending",
            "note": "Complaint filed by student",
            "timestamp": now.isoformat(),
        }

        doc = self.repos.complaints.insert(
            {
                "title": payload.title,
                "description": payload.description,
                "category": payload.category,
                "priority": payload.priority,
                "scope": payload.scope,
                "hostel": hostel,
                "location": payload.location,
                "status": "Pending",
                "created_by": actor["id"],
                "created_by_name": actor["name"],
                "assigned_to": None,
                "assigned_to_name": None,
                "sla_hours": sla_hours,
                "sla_deadline": deadline.isoformat(),
                "resolution_notes": None,
                "history": [history_entry],
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
                "resolved_at": None,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="CREATE_COMPLAINT",
            module="complaints",
            summary=f"Submitted complaint '{doc['title']}'",
            target_id=doc["id"],
        )
        return enrich_complaint(doc)

    def list_complaints(
        self,
        actor: dict[str, Any],
        status_filter: str | None = None,
        category_filter: str | None = None,
        hostel_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        """List complaints visible to the actor based on role and hostel/assignment ownership."""
        if actor["role"] == Role.GUARD.value:
            raise ForbiddenError("Guards do not have access to complaints")

        docs = self.repos.complaints.find_many(
            predicate=lambda c: (
                self._can_view(actor, c)
                and (not category_filter or c.get("category") == category_filter)
                and (not hostel_filter or c.get("hostel") == hostel_filter)
            ),
            sort_key="created_at",
            reverse=True,
        )
        enriched = [enrich_complaint(c) for c in docs]
        if status_filter:
            enriched = [
                c for c in enriched if c["status"] == status_filter or c["effective_status"] == status_filter
            ]
        return enriched

    def get_complaint(self, actor: dict[str, Any], complaint_id: str) -> dict[str, Any]:
        """Fetch a single complaint after object-level authorization check."""
        doc = self.repos.complaints.get_by_id(complaint_id)
        if doc is None:
            raise NotFoundError("Complaint not found")
        if not self._can_view(actor, doc):
            raise ForbiddenError("Access denied to this complaint")
        return enrich_complaint(doc)

    def assign_complaint(
        self, actor: dict[str, Any], complaint_id: str, payload: ComplaintAssignRequest
    ) -> dict[str, Any]:
        """Assign a complaint to a verified institutional handler."""
        if actor["role"] not in {Role.ADMIN.value, Role.WARDEN.value, Role.HOSTEL_FACULTY.value}:
            raise ForbiddenError("Only Admin, Warden, or Hostel Faculty can assign complaints")

        doc = self.repos.complaints.get_by_id(complaint_id)
        if doc is None:
            raise NotFoundError("Complaint not found")

        if actor["role"] in {r.value for r in HOSTEL_SCOPE_ROLES}:
            if doc.get("scope") != "Hostel" or doc.get("hostel") != actor.get("hostel"):
                raise ForbiddenError("You can only assign complaints for your assigned hostel")

        assignee = self.repos.users.get_by_id(payload.assigned_to)
        if assignee is None:
            raise NotFoundError("Assigned handler user not found")
        if assignee["role"] not in {r.value for r in COMPLAINT_ASSIGNEE_ROLES}:
            raise ValueError("Selected user role cannot be assigned complaints")

        now = utc_now().isoformat()
        new_status = "Assigned" if doc.get("status") in {"Pending", "Reopened"} else doc["status"]
        history = list(doc.get("history") or [])
        history.append(
            {
                "action": "Assigned",
                "actor_id": actor["id"],
                "actor_name": actor["name"],
                "actor_role": actor["role"],
                "status": new_status,
                "note": payload.note or f"Assigned to {assignee['name']} ({assignee['role']})",
                "timestamp": now,
            }
        )
        updated = self.repos.complaints.update_by_id(
            complaint_id,
            {
                "assigned_to": assignee["id"],
                "assigned_to_name": assignee["name"],
                "status": new_status,
                "history": history,
                "updated_at": now,
            },
        )
        create_notification(
            self.repos,
            assignee["id"],
            title="Complaint Assigned",
            message=f"You were assigned '{doc['title']}'",
            module="complaints",
            target_id=complaint_id,
        )
        create_notification(
            self.repos,
            doc["created_by"],
            title="Complaint Assigned",
            message=f"Your complaint '{doc['title']}' was assigned to {assignee['name']}",
            module="complaints",
            target_id=complaint_id,
        )
        return enrich_complaint(updated)

    def update_status(
        self, actor: dict[str, Any], complaint_id: str, payload: ComplaintStatusUpdateRequest
    ) -> dict[str, Any]:
        """Update complaint progress or resolution state."""
        doc = self.repos.complaints.get_by_id(complaint_id)
        if doc is None:
            raise NotFoundError("Complaint not found")

        is_admin = actor["role"] == Role.ADMIN.value
        is_hostel_manager = (
            actor["role"] in {r.value for r in HOSTEL_SCOPE_ROLES}
            and doc.get("scope") == "Hostel"
            and doc.get("hostel") == actor.get("hostel")
        )
        is_assignee = doc.get("assigned_to") == actor["id"]

        if not (is_admin or is_hostel_manager or is_assignee):
            raise ForbiddenError("You are not authorized to update this complaint status")

        now = utc_now().isoformat()
        history = list(doc.get("history") or [])
        history.append(
            {
                "action": "Status Updated",
                "actor_id": actor["id"],
                "actor_name": actor["name"],
                "actor_role": actor["role"],
                "status": payload.status,
                "note": payload.note or f"Moved to {payload.status}",
                "timestamp": now,
            }
        )
        updates: dict[str, Any] = {
            "status": payload.status,
            "history": history,
            "updated_at": now,
        }
        if payload.note:
            updates["resolution_notes"] = payload.note
        if payload.status in {"Resolved", "Closed"}:
            updates["resolved_at"] = now

        updated = self.repos.complaints.update_by_id(complaint_id, updates)
        create_notification(
            self.repos,
            doc["created_by"],
            title=f"Complaint {payload.status}",
            message=f"'{doc['title']}' status changed to {payload.status}",
            module="complaints",
            target_id=complaint_id,
        )
        return enrich_complaint(updated)

    def reopen_complaint(
        self, actor: dict[str, Any], complaint_id: str, payload: ComplaintReopenRequest
    ) -> dict[str, Any]:
        """Allow the complaint creator to reopen a Resolved or Closed complaint."""
        doc = self.repos.complaints.get_by_id(complaint_id)
        if doc is None:
            raise NotFoundError("Complaint not found")
        if doc.get("created_by") != actor["id"]:
            raise ForbiddenError("Only the student who filed the complaint can reopen it")
        if doc.get("status") not in {"Resolved", "Closed"}:
            raise ConflictError("Only Resolved or Closed complaints can be reopened")

        now = utc_now()
        sla_hours = int(doc.get("sla_hours") or 48)
        new_deadline = now + timedelta(hours=sla_hours)
        history = list(doc.get("history") or [])
        history.append(
            {
                "action": "Reopened",
                "actor_id": actor["id"],
                "actor_name": actor["name"],
                "actor_role": actor["role"],
                "status": "Reopened",
                "note": payload.reason,
                "timestamp": now.isoformat(),
            }
        )
        updated = self.repos.complaints.update_by_id(
            complaint_id,
            {
                "status": "Reopened",
                "resolved_at": None,
                "sla_deadline": new_deadline.isoformat(),
                "history": history,
                "updated_at": now.isoformat(),
            },
        )
        record_activity(
            self.repos,
            actor["id"],
            action="REOPEN_COMPLAINT",
            module="complaints",
            summary=f"Reopened complaint '{doc['title']}'",
            target_id=complaint_id,
        )
        return enrich_complaint(updated)

    def get_sla_policies(self, actor: dict[str, Any]) -> dict[str, int]:
        """Return configured SLA thresholds in hours."""
        if actor["role"] not in {
            Role.ADMIN.value,
            Role.WARDEN.value,
            Role.HOSTEL_FACULTY.value,
        }:
            raise ForbiddenError("Insufficient permissions to view SLA configuration")
        return self.repos.get_sla_policies()

    def update_sla_policies(
        self, actor: dict[str, Any], payload: SlaPoliciesUpdateRequest
    ) -> dict[str, int]:
        """Admin-only SLA policy configuration update."""
        if actor["role"] != Role.ADMIN.value:
            raise ForbiddenError("Only Administrators can modify SLA policies")
        updated = self.repos.update_sla_policies(payload.policies)
        record_activity(
            self.repos,
            actor["id"],
            action="UPDATE_SLA",
            module="complaints",
            summary="Updated complaint SLA policy thresholds",
        )
        return updated
