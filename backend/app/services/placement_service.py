"""Placement roles, skills, courses, and deterministic readiness calculation service."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import Role
from app.core.security import utc_now
from app.repositories import RepositoryRegistry
from app.schemas.placement import (
    CourseCreateRequest,
    PlacementRoleCreateRequest,
    SkillCreateRequest,
    StudentSkillsUpdateRequest,
)
from app.services.activity_helper import record_activity


class PlacementService:
    """Manages placement catalog (Admin) and student skill readiness evaluation."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def _require_admin(self, actor: dict[str, Any]) -> None:
        if actor["role"] != Role.ADMIN.value:
            raise ForbiddenError("Only Administrators can manage placement catalogs")

    def list_skills(self) -> list[dict[str, Any]]:
        return self.repos.skills.find_many(sort_key="name")

    def create_skill(self, actor: dict[str, Any], payload: SkillCreateRequest) -> dict[str, Any]:
        self._require_admin(actor)
        lowered = payload.name.strip().lower()
        existing = self.repos.skills.find_one(
            predicate=lambda s: s.get("name", "").strip().lower() == lowered
        )
        if existing is not None:
            raise ConflictError("A skill with this name already exists")
        return self.repos.skills.insert(
            {
                "name": payload.name,
                "category": payload.category,
                "description": payload.description,
                "created_at": utc_now().isoformat(),
            }
        )

    def delete_skill(self, actor: dict[str, Any], skill_id: str) -> None:
        self._require_admin(actor)
        if not self.repos.skills.delete_by_id(skill_id):
            raise NotFoundError("Skill not found")

    def list_courses(self) -> list[dict[str, Any]]:
        return self.repos.courses.find_many(sort_key="title")

    def create_course(self, actor: dict[str, Any], payload: CourseCreateRequest) -> dict[str, Any]:
        self._require_admin(actor)
        return self.repos.courses.insert(
            {
                "title": payload.title,
                "provider": payload.provider,
                "url": payload.url,
                "duration_hours": payload.duration_hours,
                "skill_ids": list(payload.skill_ids),
                "difficulty": payload.difficulty,
                "description": payload.description,
                "created_at": utc_now().isoformat(),
            }
        )

    def delete_course(self, actor: dict[str, Any], course_id: str) -> None:
        self._require_admin(actor)
        if not self.repos.courses.delete_by_id(course_id):
            raise NotFoundError("Course not found")

    def list_roles(self) -> list[dict[str, Any]]:
        return self.repos.placement_roles.find_many(sort_key="created_at", reverse=True)

    def create_role(
        self, actor: dict[str, Any], payload: PlacementRoleCreateRequest
    ) -> dict[str, Any]:
        self._require_admin(actor)
        skills_by_id = {s["id"]: s for s in self.repos.skills.find_many()}
        reqs: list[dict[str, Any]] = []
        for req in payload.required_skills:
            skill_doc = skills_by_id.get(req.skill_id)
            reqs.append(
                {
                    "skill_id": req.skill_id,
                    "skill_name": req.skill_name or (skill_doc["name"] if skill_doc else req.skill_id),
                    "weight": float(req.weight),
                }
            )
        now = utc_now().isoformat()
        doc = self.repos.placement_roles.insert(
            {
                "title": payload.title,
                "company": payload.company,
                "package_lpa": payload.package_lpa,
                "min_cgpa": payload.min_cgpa,
                "required_skills": reqs,
                "description": payload.description,
                "status": payload.status,
                "created_by": actor["id"],
                "created_at": now,
                "updated_at": now,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="CREATE_PLACEMENT_ROLE",
            module="placement",
            summary=f"Published placement role {doc['title']} at {doc['company']}",
            target_id=doc["id"],
        )
        return doc

    def update_role(
        self, actor: dict[str, Any], role_id: str, payload: PlacementRoleCreateRequest
    ) -> dict[str, Any]:
        self._require_admin(actor)
        existing = self.repos.placement_roles.get_by_id(role_id)
        if existing is None:
            raise NotFoundError("Placement role not found")
        skills_by_id = {s["id"]: s for s in self.repos.skills.find_many()}
        reqs = [
            {
                "skill_id": req.skill_id,
                "skill_name": req.skill_name
                or (skills_by_id[req.skill_id]["name"] if req.skill_id in skills_by_id else req.skill_id),
                "weight": float(req.weight),
            }
            for req in payload.required_skills
        ]
        updated = self.repos.placement_roles.update_by_id(
            role_id,
            {
                "title": payload.title,
                "company": payload.company,
                "package_lpa": payload.package_lpa,
                "min_cgpa": payload.min_cgpa,
                "required_skills": reqs,
                "description": payload.description,
                "status": payload.status,
                "updated_at": utc_now().isoformat(),
            },
        )
        return updated

    def delete_role(self, actor: dict[str, Any], role_id: str) -> None:
        self._require_admin(actor)
        if not self.repos.placement_roles.delete_by_id(role_id):
            raise NotFoundError("Placement role not found")

    def update_student_skills(
        self, actor: dict[str, Any], payload: StudentSkillsUpdateRequest
    ) -> dict[str, Any]:
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students can update their skill profile")

        cleaned_skills: list[str] = []
        seen: set[str] = set()
        for item in payload.skills:
            val = item.strip()
            if val and val.lower() not in seen:
                seen.add(val.lower())
                cleaned_skills.append(val)

        updates: dict[str, Any] = {
            "skills": cleaned_skills,
            "updated_at": utc_now().isoformat(),
        }
        if payload.completed_courses is not None:
            updates["completed_courses"] = payload.completed_courses
        if payload.cgpa is not None:
            updates["cgpa"] = payload.cgpa

        self.repos.users.update_by_id(actor["id"], updates)
        record_activity(
            self.repos,
            actor["id"],
            action="UPDATE_SKILLS",
            module="placement",
            summary=f"Updated placement profile ({len(cleaned_skills)} skills)",
        )
        return self.compute_readiness(actor)

    def compute_readiness(
        self, actor: dict[str, Any], student_id: str | None = None
    ) -> dict[str, Any]:
        """Compute skill readiness strictly via PRD formula and evaluate CGPA separately."""
        target_id = actor["id"]
        if student_id and student_id != actor["id"]:
            if actor["role"] != Role.ADMIN.value:
                raise ForbiddenError("Only Administrators can inspect another student's readiness")
            target_id = student_id

        student = self.repos.users.get_by_id(target_id)
        if student is None:
            raise NotFoundError("Student not found")

        skills_catalog = self.repos.skills.find_many()
        id_to_name = {s["id"]: s["name"] for s in skills_catalog}
        name_to_id = {s["name"].strip().lower(): s["id"] for s in skills_catalog}

        student_raw_skills = list(student.get("skills") or [])
        normalized_student_tokens: set[str] = set()
        for tok in student_raw_skills:
            t_low = tok.strip().lower()
            normalized_student_tokens.add(t_low)
            if tok in id_to_name:
                normalized_student_tokens.add(id_to_name[tok].strip().lower())
            if t_low in name_to_id:
                normalized_student_tokens.add(name_to_id[t_low].lower())

        student_cgpa = student.get("cgpa")
        courses = self.repos.courses.find_many()
        roles = self.repos.placement_roles.find_many(filters={"status": "Active"})

        breakdowns: list[dict[str, Any]] = []
        for role_doc in roles:
            reqs = role_doc.get("required_skills") or []
            total_weight = sum(float(r.get("weight", 1.0)) for r in reqs)
            matched_weight = 0.0
            matched_skills: list[str] = []
            missing_skills: list[str] = []
            missing_ids: set[str] = set()
            missing_names_lower: set[str] = set()

            for req in reqs:
                sid = str(req.get("skill_id", "")).strip()
                sname = str(req.get("skill_name") or id_to_name.get(sid) or sid).strip()
                weight = float(req.get("weight", 1.0))
                is_matched = (
                    sid.lower() in normalized_student_tokens
                    or sname.lower() in normalized_student_tokens
                )
                if is_matched:
                    matched_weight += weight
                    matched_skills.append(sname)
                else:
                    missing_skills.append(sname)
                    missing_ids.add(sid)
                    missing_names_lower.add(sname.lower())

            # PRD Formula: (matched_weights / total_weights) * 100, CGPA evaluated separately
            readiness_percent = (
                round((matched_weight / total_weight) * 100.0, 1) if total_weight > 0 else 0.0
            )
            min_cgpa = float(role_doc.get("min_cgpa") or 0.0)
            cgpa_eligible = (
                student_cgpa is not None and float(student_cgpa) >= min_cgpa
            ) if min_cgpa > 0 else True

            recommended_courses = []
            for course in courses:
                course_skills = {str(s) for s in (course.get("skill_ids") or [])}
                course_skills_lower = {s.lower() for s in course_skills}
                if course_skills & missing_ids or course_skills_lower & missing_names_lower:
                    recommended_courses.append(course)

            breakdowns.append(
                {
                    "role_id": role_doc["id"],
                    "title": role_doc["title"],
                    "company": role_doc["company"],
                    "package_lpa": role_doc.get("package_lpa"),
                    "readiness_percent": readiness_percent,
                    "matched_weight": round(matched_weight, 2),
                    "total_weight": round(total_weight, 2),
                    "matched_skills": matched_skills,
                    "missing_skills": missing_skills,
                    "min_cgpa": min_cgpa,
                    "student_cgpa": student_cgpa,
                    "cgpa_eligible": cgpa_eligible,
                    "recommended_courses": recommended_courses,
                }
            )

        return {
            "student_id": student["id"],
            "student_cgpa": student_cgpa,
            "student_skills": student_raw_skills,
            "roles": breakdowns,
        }
