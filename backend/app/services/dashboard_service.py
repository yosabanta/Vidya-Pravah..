"""Role-scoped live dashboard aggregation, notifications, and activity logs."""

from __future__ import annotations

from typing import Any

from app.core.permissions import Role
from app.repositories import RepositoryRegistry
from app.services.complaint_service import enrich_complaint


class DashboardService:
    """Computes live, non-fabricated role summaries and personal notifications/activity."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def get_summary(self, actor: dict[str, Any]) -> dict[str, Any]:
        role = actor["role"]
        user_id = actor["id"]
        hostel = actor.get("hostel")

        unread_notifications = self.repos.notifications.count(
            filters={"user_id": user_id, "read": False}
        )

        metrics: dict[str, Any] = {"unread_notifications": unread_notifications}

        if role == Role.STUDENT.value:
            my_complaints = [
                enrich_complaint(c)
                for c in self.repos.complaints.find_many(filters={"created_by": user_id})
            ]
            my_passes = self.repos.gate_passes.find_many(filters={"student_id": user_id})
            my_attendance = self.repos.attendance_records.find_many(filters={"student_id": user_id})
            metrics.update(
                {
                    "total_complaints": len(my_complaints),
                    "open_complaints": sum(
                        1 for c in my_complaints if c["status"] not in {"Resolved", "Closed"}
                    ),
                    "total_gate_passes": len(my_passes),
                    "approved_gate_passes": sum(
                        1 for p in my_passes if p["status"] == "Approved"
                    ),
                    "attendance_marked_count": len(my_attendance),
                    "skills_count": len(actor.get("skills") or []),
                }
            )
        elif role == Role.ADMIN.value:
            all_complaints = [enrich_complaint(c) for c in self.repos.complaints.find_many()]
            metrics.update(
                {
                    "total_users": self.repos.users.count(),
                    "total_complaints": len(all_complaints),
                    "overdue_complaints": sum(1 for c in all_complaints if c["is_overdue"]),
                    "pending_gate_passes": self.repos.gate_passes.count(
                        filters={"status": "Pending"}
                    ),
                    "active_placement_roles": self.repos.placement_roles.count(
                        filters={"status": "Active"}
                    ),
                    "active_attendance_sessions": self.repos.attendance_sessions.count(
                        filters={"status": "Active"}
                    ),
                }
            )
        elif role in {Role.WARDEN.value, Role.HOSTEL_FACULTY.value}:
            hostel_passes = self.repos.gate_passes.find_many(filters={"hostel": hostel}) if hostel else []
            hostel_complaints = [
                enrich_complaint(c)
                for c in self.repos.complaints.find_many(
                    predicate=lambda c: c.get("scope") == "Hostel" and c.get("hostel") == hostel
                )
            ] if hostel else []
            metrics.update(
                {
                    "hostel": hostel,
                    "pending_gate_passes": sum(
                        1 for p in hostel_passes if p["status"] == "Pending"
                    ),
                    "approved_gate_passes": sum(
                        1 for p in hostel_passes if p["status"] == "Approved"
                    ),
                    "hostel_complaints": len(hostel_complaints),
                    "overdue_hostel_complaints": sum(
                        1 for c in hostel_complaints if c["is_overdue"]
                    ),
                }
            )
        elif role in {Role.TEACHER.value, Role.LAB_ASSISTANT.value}:
            my_sessions = self.repos.attendance_sessions.find_many(
                filters={"created_by": user_id}
            )
            assigned_complaints = self.repos.complaints.find_many(
                filters={"assigned_to": user_id}
            )
            my_materials = self.repos.materials.find_many(filters={"created_by": user_id})
            metrics.update(
                {
                    "active_sessions": sum(
                        1 for s in my_sessions if s["status"] == "Active"
                    ),
                    "total_sessions": len(my_sessions),
                    "assigned_complaints": len(assigned_complaints),
                    "materials_published": len(my_materials),
                }
            )
        elif role == Role.STAFF.value:
            assigned_complaints = [
                enrich_complaint(c)
                for c in self.repos.complaints.find_many(filters={"assigned_to": user_id})
            ]
            metrics.update(
                {
                    "assigned_complaints": len(assigned_complaints),
                    "open_assigned_complaints": sum(
                        1 for c in assigned_complaints if c["status"] not in {"Resolved", "Closed"}
                    ),
                    "resolved_complaints": sum(
                        1 for c in assigned_complaints if c["status"] in {"Resolved", "Closed"}
                    ),
                }
            )
        elif role == Role.GUARD.value:
            logs = self.repos.guard_logs.find_many()
            metrics.update(
                {
                    "total_scans": len(logs),
                    "valid_scans": sum(1 for l in logs if l["result"] == "VALID"),
                    "rejected_scans": sum(1 for l in logs if l["result"] != "VALID"),
                }
            )

        return {"role": role, "metrics": metrics}

    def list_notifications(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        return self.repos.notifications.find_many(
            filters={"user_id": actor["id"]}, sort_key="created_at", reverse=True
        )

    def mark_all_notifications_read(self, actor: dict[str, Any]) -> dict[str, int]:
        items = self.repos.notifications.find_many(
            filters={"user_id": actor["id"], "read": False}
        )
        for item in items:
            self.repos.notifications.update_by_id(item["id"], {"read": True})
        return {"marked_read": len(items)}

    def list_activity(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        return self.repos.activity_logs.find_many(
            filters={"user_id": actor["id"]}, sort_key="timestamp", reverse=True
        )
