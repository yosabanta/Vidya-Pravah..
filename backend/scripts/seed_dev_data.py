"""Controlled, idempotent development seeder for VidyaPravah (`vidyapravah_dev` ONLY).

Safety guarantees:
1. Refuses to run if target database is `vidyapravah` (production) or anything other than `vidyapravah_dev`.
2. Refuses to run unless APP_ENV is positively identified as development/test/local.
3. Requires explicit `--confirm` for writes (or `--dry-run` for zero-write preview).
4. Never logs or exposes MongoDB URIs, credentials, passwords, hashes, OTPs, or secrets.
5. Never generates fake active QR tokens, fake OTP SMS messages, or fake biometric templates/consent.
"""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.core.permissions import Role  # noqa: E402
from app.core.security import hash_password, hash_value, utc_now  # noqa: E402
from app.db.mongo import mongo_manager  # noqa: E402
from app.repositories import RepositoryRegistry  # noqa: E402
from app.repositories.repository_registry import DEFAULT_SLA_POLICIES  # noqa: E402
from app.schemas.attendance import AttendanceSessionCreateRequest  # noqa: E402
from app.schemas.complaint import ComplaintCreateRequest  # noqa: E402
from app.schemas.gatepass import GatePassCreateRequest  # noqa: E402
from app.schemas.help_request import HelpRequestCreateRequest  # noqa: E402
from app.schemas.material import MaterialCreateRequest  # noqa: E402
from app.schemas.notice import NoticeCreateRequest  # noqa: E402
from app.schemas.placement import (  # noqa: E402
    CourseCreateRequest,
    PlacementRoleCreateRequest,
    SkillCreateRequest,
)
from app.schemas.user import AdminCreateUserRequest  # noqa: E402

PROTECTED_PRODUCTION_DB = "vidyapravah"
TARGET_DEV_DB = "vidyapravah_dev"
ALLOWED_DEV_ENVS = {"development", "dev", "test", "testing", "local"}
DEV_SEED_TAG = "vidyapravah_dev_seed_v1"


def _resolve_dev_password(dry_run: bool) -> str:
    """Load development seed password from VP_DEV_SEED_PASSWORD or prompt interactively."""
    env_pw = os.getenv("VP_DEV_SEED_PASSWORD", "").strip()
    if env_pw:
        return env_pw
    if dry_run:
        return f"DryRun-{secrets.token_urlsafe(12)}"
    if sys.stdin.isatty():
        prompted = getpass.getpass("Enter VP_DEV_SEED_PASSWORD for seeded dev accounts: ").strip()
        if prompted:
            return prompted
    print(
        "[ERROR] Set VP_DEV_SEED_PASSWORD in your environment before running --confirm.",
        file=sys.stderr,
    )
    sys.exit(2)


def _redact_uri_host(uri: str) -> str:
    """Return scheme and cluster host only, strictly stripping credentials and query params."""
    if not uri:
        return "<missing>"
    parsed = urlsplit(uri)
    host_part = parsed.hostname or "<unknown-host>"
    return f"{parsed.scheme}://<redacted>@{host_part}"


def validate_safety(target_db: str) -> str:
    """Verify environment and database isolation before touching MongoDB."""
    settings = get_settings()
    env_val = settings.app_env.strip().lower()
    if env_val not in ALLOWED_DEV_ENVS:
        print(
            f"[SAFETY REFUSAL] APP_ENV='{settings.app_env}' is not a development/test environment.",
            file=sys.stderr,
        )
        sys.exit(2)

    if not settings.mongodb_uri.strip():
        print("[SAFETY REFUSAL] MONGODB_URI is not configured.", file=sys.stderr)
        sys.exit(2)

    configured_db = settings.mongodb_db_name.strip()
    requested_db = target_db.strip()

    print(f"[SAFETY] Environment mode: {settings.app_env}")
    print(f"[SAFETY] Cluster target: {_redact_uri_host(settings.mongodb_uri)}")
    print(f"[SAFETY] Configured .env DB: {configured_db} (protected)")
    print(f"[SAFETY] Requested target DB: {requested_db}")

    if requested_db.lower() == PROTECTED_PRODUCTION_DB:
        print(
            "[SAFETY REFUSAL] Refusing to seed production database 'vidyapravah'.",
            file=sys.stderr,
        )
        sys.exit(2)

    if requested_db != TARGET_DEV_DB:
        print(
            f"[SAFETY REFUSAL] Seeder only permits target database '{TARGET_DEV_DB}', got '{requested_db}'.",
            file=sys.stderr,
        )
        sys.exit(2)

    return TARGET_DEV_DB


def _build_seed_payloads(dev_password: str) -> dict[str, list[dict[str, Any]]]:
    """Construct cohesive, fictional institutional records validated against Pydantic schemas."""
    now = utc_now()
    pwd_hash = hash_password(dev_password)

    def ts(days_offset: float = 0, hours_offset: float = 0) -> str:
        return (now + timedelta(days=days_offset, hours=hours_offset)).isoformat()

    # 1. Users across ALL 8 approved roles (no additional roles, zero biometric consent/enrollment)
    user_specs: list[dict[str, Any]] = [
        {
            "id": "dev_usr_admin_01",
            "name": "Ananya Deshmukh",
            "email": "admin.dev@vidyapravah.edu.example",
            "role": Role.ADMIN,
            "employee_id": "EMP-DEV-001",
            "department": "Administration",
            "phone": "+91-90000-00001",
        },
        {
            "id": "dev_usr_warden_h1",
            "name": "Rajesh Kulkarni",
            "email": "warden.h1.dev@vidyapravah.edu.example",
            "role": Role.WARDEN,
            "hostel": "H1",
            "employee_id": "EMP-DEV-101",
            "department": "Hostel Affairs",
            "phone": "+91-90000-00101",
        },
        {
            "id": "dev_usr_warden_h2",
            "name": "Meera Nair",
            "email": "warden.h2.dev@vidyapravah.edu.example",
            "role": Role.WARDEN,
            "hostel": "H2",
            "employee_id": "EMP-DEV-102",
            "department": "Hostel Affairs",
            "phone": "+91-90000-00102",
        },
        {
            "id": "dev_usr_hfac_h1",
            "name": "Dr. Suresh Iyer",
            "email": "hfaculty.h1.dev@vidyapravah.edu.example",
            "role": Role.HOSTEL_FACULTY,
            "hostel": "H1",
            "employee_id": "EMP-DEV-201",
            "department": "Hostel Welfare",
            "phone": "+91-90000-00201",
        },
        {
            "id": "dev_usr_hfac_h2",
            "name": "Prof. Kavita Joshi",
            "email": "hfaculty.h2.dev@vidyapravah.edu.example",
            "role": Role.HOSTEL_FACULTY,
            "hostel": "H2",
            "employee_id": "EMP-DEV-202",
            "department": "Hostel Welfare",
            "phone": "+91-90000-00202",
        },
        {
            "id": "dev_usr_teacher_cs",
            "name": "Dr. Arvind Menon",
            "email": "teacher.cs.dev@vidyapravah.edu.example",
            "role": Role.TEACHER,
            "employee_id": "EMP-DEV-301",
            "department": "Computer Science & Engineering",
            "phone": "+91-90000-00301",
        },
        {
            "id": "dev_usr_teacher_ec",
            "name": "Prof. Nandini Rao",
            "email": "teacher.ec.dev@vidyapravah.edu.example",
            "role": Role.TEACHER,
            "employee_id": "EMP-DEV-302",
            "department": "Electronics & Communication",
            "phone": "+91-90000-00302",
        },
        {
            "id": "dev_usr_lab_01",
            "name": "Vikram Joshi",
            "email": "lab.assistant.dev@vidyapravah.edu.example",
            "role": Role.LAB_ASSISTANT,
            "employee_id": "EMP-DEV-401",
            "department": "Computer Science & Engineering",
            "phone": "+91-90000-00401",
        },
        {
            "id": "dev_usr_staff_01",
            "name": "Manoj Tiwari",
            "email": "staff.maint.dev@vidyapravah.edu.example",
            "role": Role.STAFF,
            "employee_id": "EMP-DEV-501",
            "department": "Campus Maintenance",
            "phone": "+91-90000-00501",
        },
        {
            "id": "dev_usr_staff_02",
            "name": "Sunita Verma",
            "email": "staff.it.dev@vidyapravah.edu.example",
            "role": Role.STAFF,
            "employee_id": "EMP-DEV-502",
            "department": "Campus IT Services",
            "phone": "+91-90000-00502",
        },
        {
            "id": "dev_usr_guard_01",
            "name": "Harish Chauhan",
            "email": "guard.gate.dev@vidyapravah.edu.example",
            "role": Role.GUARD,
            "employee_id": "EMP-DEV-601",
            "department": "Campus Security",
            "phone": "+91-90000-00601",
        },
        {
            "id": "dev_usr_stu_01",
            "name": "Aarav Sharma",
            "email": "aarav.sharma.dev@vidyapravah.edu.example",
            "role": Role.STUDENT,
            "hostel": "H1",
            "room_number": "H1-204",
            "roll_number": "24CSE101",
            "registration_number": "REG2024CSE101",
            "department": "Computer Science & Engineering",
            "semester": "6",
            "section": "A",
            "cgpa": 8.6,
            "phone": "+91-98000-00101",
            "skills": ["Python", "FastAPI", "SQL", "Git"],
            "completed_courses": ["dev_crs_01"],
        },
        {
            "id": "dev_usr_stu_02",
            "name": "Priya Patel",
            "email": "priya.patel.dev@vidyapravah.edu.example",
            "role": Role.STUDENT,
            "hostel": "H2",
            "room_number": "H2-312",
            "roll_number": "24CSE102",
            "registration_number": "REG2024CSE102",
            "department": "Computer Science & Engineering",
            "semester": "6",
            "section": "A",
            "cgpa": 9.1,
            "phone": "+91-98000-00102",
            "skills": ["Python", "FastAPI", "MongoDB", "Docker", "SQL"],
            "completed_courses": ["dev_crs_01", "dev_crs_02"],
        },
        {
            "id": "dev_usr_stu_03",
            "name": "Rohan Gupta",
            "email": "rohan.gupta.dev@vidyapravah.edu.example",
            "role": Role.STUDENT,
            "hostel": "H1",
            "room_number": "H1-118",
            "roll_number": "24ECE205",
            "registration_number": "REG2024ECE205",
            "department": "Electronics & Communication",
            "semester": "4",
            "section": "B",
            "cgpa": 7.8,
            "phone": "+91-98000-00103",
            "skills": ["Embedded C", "Python"],
            "completed_courses": [],
        },
        {
            "id": "dev_usr_stu_04",
            "name": "Sneha Reddy",
            "email": "sneha.reddy.dev@vidyapravah.edu.example",
            "role": Role.STUDENT,
            "hostel": None,
            "room_number": None,
            "roll_number": "24CSE108",
            "registration_number": "REG2024CSE108",
            "department": "Computer Science & Engineering",
            "semester": "6",
            "section": "A",
            "cgpa": 8.2,
            "phone": "+91-98000-00104",
            "skills": ["JavaScript", "Python", "Git"],
            "completed_courses": ["dev_crs_03"],
        },
        {
            "id": "dev_usr_stu_05",
            "name": "Kabir Malhotra",
            "email": "kabir.malhotra.dev@vidyapravah.edu.example",
            "role": Role.STUDENT,
            "hostel": "H1",
            "room_number": "H1-309",
            "roll_number": "24MEC304",
            "registration_number": "REG2024MEC304",
            "department": "Mechanical Engineering",
            "semester": "4",
            "section": "C",
            "cgpa": 7.4,
            "phone": "+91-98000-00105",
            "skills": ["Python", "SQL"],
            "completed_courses": [],
        },
    ]

    users: list[dict[str, Any]] = []
    for spec in user_specs:
        validated = AdminCreateUserRequest(
            name=spec["name"],
            email=spec["email"],
            password=dev_password,
            role=spec["role"],
            hostel=spec.get("hostel"),
            room_number=spec.get("room_number"),
            roll_number=spec.get("roll_number"),
            registration_number=spec.get("registration_number"),
            employee_id=spec.get("employee_id"),
            department=spec.get("department"),
            semester=spec.get("semester"),
            cgpa=spec.get("cgpa"),
            phone=spec.get("phone"),
        )
        users.append(
            {
                "id": spec["id"],
                "name": validated.name,
                "email": validated.email.lower(),
                "password_hash": pwd_hash,
                "role": validated.role.value,
                "status": "active",
                "hostel": validated.hostel,
                "room_number": validated.room_number,
                "roll_number": validated.roll_number,
                "registration_number": validated.registration_number,
                "employee_id": validated.employee_id,
                "department": validated.department,
                "semester": validated.semester,
                "section": spec.get("section"),
                "cgpa": validated.cgpa,
                "phone": validated.phone,
                "skills": list(spec.get("skills") or []),
                "completed_courses": list(spec.get("completed_courses") or []),
                "biometric_enrolled": False,
                "biometric_consent": False,
                "created_at": ts(days_offset=-15),
                "updated_at": ts(days_offset=-1),
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    # 2. Placement Skills, Courses & Fictional Target Roles
    skill_specs = [
        ("dev_skl_python", "Python", "Programming", "Core backend scripting and data structures"),
        ("dev_skl_fastapi", "FastAPI", "Backend", "REST API design with Pydantic v2"),
        ("dev_skl_sql", "SQL", "Database", "Relational queries, joins, and indexing"),
        ("dev_skl_mongodb", "MongoDB", "Database", "Document modeling and Atlas indexing"),
        ("dev_skl_docker", "Docker", "DevOps", "Container packaging and local compose"),
        ("dev_skl_js", "JavaScript", "Frontend", "DOM APIs and asynchronous fetch workflows"),
        ("dev_skl_git", "Git", "Tooling", "Branching, code review, and release tagging"),
        ("dev_skl_embc", "Embedded C", "Systems", "Microcontroller firmware and serial IO"),
    ]
    skills: list[dict[str, Any]] = []
    for sid, name, cat, desc in skill_specs:
        v = SkillCreateRequest(name=name, category=cat, description=desc)
        skills.append(
            {
                "id": sid,
                "name": v.name,
                "category": v.category,
                "description": v.description,
                "created_at": ts(days_offset=-14),
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    course_specs = [
        (
            "dev_crs_01",
            "Backend APIs with Python & FastAPI [Dev Demo]",
            "OpenCourse Demo Academy",
            "https://example.org/courses/fastapi-backend-demo",
            18,
            ["dev_skl_python", "dev_skl_fastapi"],
            "Intermediate",
            "Fictional development reference course for REST API fundamentals.",
        ),
        (
            "dev_crs_02",
            "NoSQL Modeling & Containerization [Dev Demo]",
            "CloudSandbox Institute",
            "https://example.org/courses/nosql-docker-demo",
            24,
            ["dev_skl_mongodb", "dev_skl_docker"],
            "Intermediate",
            "Fictional development course covering MongoDB indexing and Docker.",
        ),
        (
            "dev_crs_03",
            "Modern Web Frontend Essentials [Dev Demo]",
            "OpenWeb Lab",
            "https://example.org/courses/web-frontend-demo",
            14,
            ["dev_skl_js", "dev_skl_git"],
            "Beginner",
            "Fictional development course on JavaScript and Git collaboration.",
        ),
    ]
    courses: list[dict[str, Any]] = []
    for cid, title, prov, url, hrs, sids, diff, desc in course_specs:
        v = CourseCreateRequest(
            title=title,
            provider=prov,
            url=url,
            duration_hours=hrs,
            skill_ids=sids,
            difficulty=diff,
            description=desc,
        )
        courses.append(
            {
                "id": cid,
                "title": v.title,
                "provider": v.provider,
                "url": v.url,
                "duration_hours": v.duration_hours,
                "skill_ids": list(v.skill_ids),
                "difficulty": v.difficulty,
                "description": v.description,
                "created_at": ts(days_offset=-12),
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    role_specs = [
        (
            "dev_prole_01",
            "Junior Backend Engineer",
            "NorthStar Cloud Systems [Fictional Dev]",
            8.5,
            7.5,
            "Active",
            [
                {"skill_id": "dev_skl_python", "skill_name": "Python", "weight": 30.0},
                {"skill_id": "dev_skl_fastapi", "skill_name": "FastAPI", "weight": 30.0},
                {"skill_id": "dev_skl_sql", "skill_name": "SQL", "weight": 20.0},
                {"skill_id": "dev_skl_mongodb", "skill_name": "MongoDB", "weight": 20.0},
            ],
            "Fictional development placement role for API engineering readiness checks.",
        ),
        (
            "dev_prole_02",
            "Platform DevOps Trainee",
            "IndusPay FinTech Labs [Fictional Dev]",
            9.0,
            8.0,
            "Active",
            [
                {"skill_id": "dev_skl_python", "skill_name": "Python", "weight": 25.0},
                {"skill_id": "dev_skl_docker", "skill_name": "Docker", "weight": 35.0},
                {"skill_id": "dev_skl_git", "skill_name": "Git", "weight": 20.0},
                {"skill_id": "dev_skl_sql", "skill_name": "SQL", "weight": 20.0},
            ],
            "Fictional development placement role for DevOps readiness simulation.",
        ),
        (
            "dev_prole_03",
            "Embedded Firmware Intern",
            "Kaveri Robotics Pvt Ltd [Fictional Dev]",
            7.2,
            7.0,
            "Closed",
            [
                {"skill_id": "dev_skl_embc", "skill_name": "Embedded C", "weight": 50.0},
                {"skill_id": "dev_skl_python", "skill_name": "Python", "weight": 30.0},
                {"skill_id": "dev_skl_git", "skill_name": "Git", "weight": 20.0},
            ],
            "Fictional closed cohort announcement for historical readiness comparison.",
        ),
    ]
    placement_roles: list[dict[str, Any]] = []
    for rid, title, company, pkg, min_cgpa, st, reqs, desc in role_specs:
        v = PlacementRoleCreateRequest(
            title=title,
            company=company,
            package_lpa=pkg,
            min_cgpa=min_cgpa,
            required_skills=reqs,
            description=desc,
            status=st,
        )
        placement_roles.append(
            {
                "id": rid,
                "title": v.title,
                "company": v.company,
                "package_lpa": v.package_lpa,
                "min_cgpa": v.min_cgpa,
                "required_skills": [r.model_dump() for r in v.required_skills],
                "description": v.description,
                "status": v.status,
                "created_by": "dev_usr_admin_01",
                "created_at": ts(days_offset=-10),
                "updated_at": ts(days_offset=-2),
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    # 3. Hostel Gate Passes (Pending, Approved without active production-like token, Used, Rejected, Expired)
    # ZERO active qr_tokens documents are seeded.
    gatepass_inputs = [
        GatePassCreateRequest(
            reason="Dental appointment near campus",
            destination="Sector-4 Dental Clinic",
            pass_type="Medical",
            hostel="H1",
            departure_time=ts(hours_offset=4),
            expected_return_time=ts(hours_offset=9),
            emergency_contact="+91-98000-00101",
        ),
        GatePassCreateRequest(
            reason="Weekend home visit",
            destination="Model Town Residence",
            pass_type="Weekend",
            hostel="H2",
            departure_time=ts(days_offset=1, hours_offset=2),
            expected_return_time=ts(days_offset=2, hours_offset=18),
            emergency_contact="+91-98000-00102",
        ),
        GatePassCreateRequest(
            reason="Inter-college robotics workshop",
            destination="Regional Tech Hub Auditorium",
            pass_type="Day Out",
            hostel="H1",
            departure_time=ts(hours_offset=2),
            expected_return_time=ts(hours_offset=10),
            emergency_contact="+91-98000-00103",
        ),
        GatePassCreateRequest(
            reason="Bank KYC verification visit",
            destination="Main Market Branch",
            pass_type="Day Out",
            hostel="H1",
            departure_time=ts(days_offset=-3, hours_offset=2),
            expected_return_time=ts(days_offset=-3, hours_offset=6),
            emergency_contact="+91-98000-00101",
        ),
        GatePassCreateRequest(
            reason="Late-night off-campus outing",
            destination="Downtown Plaza",
            pass_type="Day Out",
            hostel="H1",
            departure_time=ts(days_offset=-1, hours_offset=18),
            expected_return_time=ts(days_offset=-1, hours_offset=23),
            emergency_contact="+91-98000-00105",
        ),
        GatePassCreateRequest(
            reason="Bookstore syllabus collection",
            destination="University Road Book Mart",
            pass_type="Day Out",
            hostel="H2",
            departure_time=ts(days_offset=-5, hours_offset=3),
            expected_return_time=ts(days_offset=-5, hours_offset=7),
            emergency_contact="+91-98000-00102",
        ),
    ]

    gate_passes = [
        {
            "id": "dev_gp_pending_h1",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "roll_number": "24CSE101",
            "hostel": "H1",
            "reason": gatepass_inputs[0].reason,
            "destination": gatepass_inputs[0].destination,
            "pass_type": gatepass_inputs[0].pass_type,
            "departure_time": gatepass_inputs[0].departure_time,
            "expected_return_time": gatepass_inputs[0].expected_return_time,
            "emergency_contact": gatepass_inputs[0].emergency_contact,
            "status": "Pending",
            "decided_by": None,
            "decided_by_name": None,
            "decision_note": None,
            "decided_at": None,
            "qr_token_id": None,
            "created_at": ts(hours_offset=-2),
            "updated_at": ts(hours_offset=-2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_gp_pending_h2",
            "student_id": "dev_usr_stu_02",
            "student_name": "Priya Patel",
            "roll_number": "24CSE102",
            "hostel": "H2",
            "reason": gatepass_inputs[1].reason,
            "destination": gatepass_inputs[1].destination,
            "pass_type": gatepass_inputs[1].pass_type,
            "departure_time": gatepass_inputs[1].departure_time,
            "expected_return_time": gatepass_inputs[1].expected_return_time,
            "emergency_contact": gatepass_inputs[1].emergency_contact,
            "status": "Pending",
            "decided_by": None,
            "decided_by_name": None,
            "decision_note": None,
            "decided_at": None,
            "qr_token_id": None,
            "created_at": ts(hours_offset=-3),
            "updated_at": ts(hours_offset=-3),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_gp_approved_h1",
            "student_id": "dev_usr_stu_03",
            "student_name": "Rohan Gupta",
            "roll_number": "24ECE205",
            "hostel": "H1",
            "reason": gatepass_inputs[2].reason,
            "destination": gatepass_inputs[2].destination,
            "pass_type": gatepass_inputs[2].pass_type,
            "departure_time": gatepass_inputs[2].departure_time,
            "expected_return_time": gatepass_inputs[2].expected_return_time,
            "emergency_contact": gatepass_inputs[2].emergency_contact,
            "status": "Approved",
            "decided_by": "dev_usr_warden_h1",
            "decided_by_name": "Rajesh Kulkarni",
            "decision_note": "Approved for academic workshop (no seeded active QR token).",
            "decided_at": ts(hours_offset=-1),
            "qr_token_id": None,
            "created_at": ts(hours_offset=-5),
            "updated_at": ts(hours_offset=-1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_gp_used_h1",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "roll_number": "24CSE101",
            "hostel": "H1",
            "reason": gatepass_inputs[3].reason,
            "destination": gatepass_inputs[3].destination,
            "pass_type": gatepass_inputs[3].pass_type,
            "departure_time": gatepass_inputs[3].departure_time,
            "expected_return_time": gatepass_inputs[3].expected_return_time,
            "emergency_contact": gatepass_inputs[3].emergency_contact,
            "status": "Used",
            "decided_by": "dev_usr_warden_h1",
            "decided_by_name": "Rajesh Kulkarni",
            "decision_note": "Approved and redeemed at main gate.",
            "decided_at": ts(days_offset=-3, hours_offset=1),
            "qr_token_id": "dev_qrt_used_01",
            "created_at": ts(days_offset=-3),
            "updated_at": ts(days_offset=-3, hours_offset=2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_gp_rejected_h1",
            "student_id": "dev_usr_stu_05",
            "student_name": "Kabir Malhotra",
            "roll_number": "24MEC304",
            "hostel": "H1",
            "reason": gatepass_inputs[4].reason,
            "destination": gatepass_inputs[4].destination,
            "pass_type": gatepass_inputs[4].pass_type,
            "departure_time": gatepass_inputs[4].departure_time,
            "expected_return_time": gatepass_inputs[4].expected_return_time,
            "emergency_contact": gatepass_inputs[4].emergency_contact,
            "status": "Rejected",
            "decided_by": "dev_usr_warden_h1",
            "decided_by_name": "Rajesh Kulkarni",
            "decision_note": "Outside permitted evening return window.",
            "decided_at": ts(days_offset=-1, hours_offset=-1),
            "qr_token_id": None,
            "created_at": ts(days_offset=-1, hours_offset=-4),
            "updated_at": ts(days_offset=-1, hours_offset=-1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_gp_expired_h2",
            "student_id": "dev_usr_stu_02",
            "student_name": "Priya Patel",
            "roll_number": "24CSE102",
            "hostel": "H2",
            "reason": gatepass_inputs[5].reason,
            "destination": gatepass_inputs[5].destination,
            "pass_type": gatepass_inputs[5].pass_type,
            "departure_time": gatepass_inputs[5].departure_time,
            "expected_return_time": gatepass_inputs[5].expected_return_time,
            "emergency_contact": gatepass_inputs[5].emergency_contact,
            "status": "Expired",
            "decided_by": "dev_usr_warden_h2",
            "decided_by_name": "Meera Nair",
            "decision_note": "Historical pass expired prior to exit scan.",
            "decided_at": ts(days_offset=-5, hours_offset=1),
            "qr_token_id": "dev_qrt_exp_01",
            "created_at": ts(days_offset=-5),
            "updated_at": ts(days_offset=-4),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    # Non-active historical qr_tokens ONLY (Used / Expired; never Active)
    qr_tokens = [
        {
            "id": "dev_qrt_used_01",
            "gate_pass_id": "dev_gp_used_h1",
            "student_id": "dev_usr_stu_01",
            "token_hash": hash_value("DEV-SEED-HISTORICAL-USED-01"),
            "token_preview": "DEV-USED-0...",
            "token_ciphertext": None,
            "status": "Used",
            "issued_at": ts(days_offset=-3, hours_offset=1),
            "expires_at": ts(days_offset=-2, hours_offset=1),
            "used_at": ts(days_offset=-3, hours_offset=2),
            "verified_by": "dev_usr_guard_01",
            "revoked_at": None,
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_qrt_exp_01",
            "gate_pass_id": "dev_gp_expired_h2",
            "student_id": "dev_usr_stu_02",
            "token_hash": hash_value("DEV-SEED-HISTORICAL-EXPIRED-02"),
            "token_preview": "DEV-EXP-02...",
            "token_ciphertext": None,
            "status": "Expired",
            "issued_at": ts(days_offset=-5, hours_offset=1),
            "expires_at": ts(days_offset=-4, hours_offset=1),
            "used_at": None,
            "verified_by": None,
            "revoked_at": None,
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    guard_logs = [
        {
            "id": "dev_glog_01",
            "token_preview": "DEV-USED-0...",
            "gate_pass_id": "dev_gp_used_h1",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "hostel": "H1",
            "guard_id": "dev_usr_guard_01",
            "guard_name": "Harish Chauhan",
            "result": "VALID",
            "message": "Approved H1 gate pass verified and consumed at Gate 1.",
            "timestamp": ts(days_offset=-3, hours_offset=2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_glog_02",
            "token_preview": "DEV-EXP-02...",
            "gate_pass_id": "dev_gp_expired_h2",
            "student_id": "dev_usr_stu_02",
            "student_name": "Priya Patel",
            "hostel": "H2",
            "guard_id": "dev_usr_guard_01",
            "guard_name": "Harish Chauhan",
            "result": "EXPIRED",
            "message": "Gate pass QR expired before check-out.",
            "timestamp": ts(days_offset=-4, hours_offset=3),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_glog_03",
            "token_preview": "DEV-UNKNWN...",
            "gate_pass_id": None,
            "student_id": None,
            "student_name": None,
            "hostel": None,
            "guard_id": "dev_usr_guard_01",
            "guard_name": "Harish Chauhan",
            "result": "INVALID",
            "message": "Unrecognized test scan entry recorded for guard log history.",
            "timestamp": ts(days_offset=-1, hours_offset=1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    # 4. Attendance Sessions & Present/Absent Records (multiple subjects, dates, semesters; zero active tokens pre-seeded)
    sess_schemas = [
        AttendanceSessionCreateRequest(
            subject="Operating Systems",
            course_code="CS301",
            department="Computer Science & Engineering",
            semester="6",
            room="LH-201 Sec A",
            token_ttl_seconds=30,
            assigned_to="dev_usr_lab_01",
            attendance_mode="BIOMETRIC_AND_QR",
            allow_qr_fallback=True,
        ),
        AttendanceSessionCreateRequest(
            subject="Database Management Systems Lab",
            course_code="CS304L",
            department="Computer Science & Engineering",
            semester="6",
            room="Lab-B Sec A",
            token_ttl_seconds=30,
            assigned_to="dev_usr_lab_01",
            attendance_mode="QR_ONLY",
            allow_qr_fallback=True,
        ),
        AttendanceSessionCreateRequest(
            subject="Computer Networks",
            course_code="CS308",
            department="Computer Science & Engineering",
            semester="6",
            room="LH-104 Sec A",
            token_ttl_seconds=30,
            assigned_to=None,
            attendance_mode="QR_ONLY",
            allow_qr_fallback=True,
        ),
        AttendanceSessionCreateRequest(
            subject="Digital Signal Processing",
            course_code="EC204",
            department="Electronics & Communication",
            semester="4",
            room="EC-105 Sec B",
            token_ttl_seconds=30,
            assigned_to=None,
            attendance_mode="QR_ONLY",
            allow_qr_fallback=True,
        ),
    ]

    attendance_sessions = [
        {
            "id": "dev_asess_01",
            "subject": sess_schemas[0].subject,
            "course_code": sess_schemas[0].course_code,
            "department": sess_schemas[0].department,
            "semester": sess_schemas[0].semester,
            "room": sess_schemas[0].room,
            "created_by": "dev_usr_teacher_cs",
            "created_by_name": "Dr. Arvind Menon",
            "assigned_to": "dev_usr_lab_01",
            "assigned_to_name": "Vikram Joshi",
            "attendance_mode": sess_schemas[0].attendance_mode,
            "allow_qr_fallback": sess_schemas[0].allow_qr_fallback,
            "status": "Active",
            "token_ttl_seconds": sess_schemas[0].token_ttl_seconds,
            "created_at": ts(hours_offset=-1),
            "closed_at": None,
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_asess_02",
            "subject": sess_schemas[1].subject,
            "course_code": sess_schemas[1].course_code,
            "department": sess_schemas[1].department,
            "semester": sess_schemas[1].semester,
            "room": sess_schemas[1].room,
            "created_by": "dev_usr_teacher_cs",
            "created_by_name": "Dr. Arvind Menon",
            "assigned_to": "dev_usr_lab_01",
            "assigned_to_name": "Vikram Joshi",
            "attendance_mode": sess_schemas[1].attendance_mode,
            "allow_qr_fallback": sess_schemas[1].allow_qr_fallback,
            "status": "Closed",
            "token_ttl_seconds": sess_schemas[1].token_ttl_seconds,
            "created_at": ts(days_offset=-2),
            "closed_at": ts(days_offset=-2, hours_offset=2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_asess_03",
            "subject": sess_schemas[2].subject,
            "course_code": sess_schemas[2].course_code,
            "department": sess_schemas[2].department,
            "semester": sess_schemas[2].semester,
            "room": sess_schemas[2].room,
            "created_by": "dev_usr_teacher_cs",
            "created_by_name": "Dr. Arvind Menon",
            "assigned_to": None,
            "assigned_to_name": None,
            "attendance_mode": sess_schemas[2].attendance_mode,
            "allow_qr_fallback": sess_schemas[2].allow_qr_fallback,
            "status": "Closed",
            "token_ttl_seconds": sess_schemas[2].token_ttl_seconds,
            "created_at": ts(days_offset=-4),
            "closed_at": ts(days_offset=-4, hours_offset=1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_asess_04",
            "subject": sess_schemas[3].subject,
            "course_code": sess_schemas[3].course_code,
            "department": sess_schemas[3].department,
            "semester": sess_schemas[3].semester,
            "room": sess_schemas[3].room,
            "created_by": "dev_usr_teacher_ec",
            "created_by_name": "Prof. Nandini Rao",
            "assigned_to": None,
            "assigned_to_name": None,
            "attendance_mode": sess_schemas[3].attendance_mode,
            "allow_qr_fallback": sess_schemas[3].allow_qr_fallback,
            "status": "Closed",
            "token_ttl_seconds": sess_schemas[3].token_ttl_seconds,
            "created_at": ts(days_offset=-6),
            "closed_at": ts(days_offset=-6, hours_offset=1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    attendance_records = [
        {
            "id": "dev_arec_01",
            "session_id": "dev_asess_01",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "roll_number": "24CSE101",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_FALLBACK",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(hours_offset=-0.5),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_02",
            "session_id": "dev_asess_02",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "roll_number": "24CSE101",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_ONLY",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(days_offset=-2, hours_offset=0.2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_03",
            "session_id": "dev_asess_02",
            "student_id": "dev_usr_stu_02",
            "student_name": "Priya Patel",
            "roll_number": "24CSE102",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_ONLY",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(days_offset=-2, hours_offset=0.25),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_04",
            "session_id": "dev_asess_02",
            "student_id": "dev_usr_stu_04",
            "student_name": "Sneha Reddy",
            "roll_number": "24CSE108",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "MANUAL_TEACHER",
            "confidence_score": None,
            "distance": None,
            "status": "Absent",
            "marked_at": ts(days_offset=-2, hours_offset=1.8),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_05",
            "session_id": "dev_asess_03",
            "student_id": "dev_usr_stu_01",
            "student_name": "Aarav Sharma",
            "roll_number": "24CSE101",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "MANUAL_TEACHER",
            "confidence_score": None,
            "distance": None,
            "status": "Absent",
            "marked_at": ts(days_offset=-4, hours_offset=0.9),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_06",
            "session_id": "dev_asess_03",
            "student_id": "dev_usr_stu_02",
            "student_name": "Priya Patel",
            "roll_number": "24CSE102",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_ONLY",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(days_offset=-4, hours_offset=0.15),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_07",
            "session_id": "dev_asess_03",
            "student_id": "dev_usr_stu_04",
            "student_name": "Sneha Reddy",
            "roll_number": "24CSE108",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_ONLY",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(days_offset=-4, hours_offset=0.2),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_arec_08",
            "session_id": "dev_asess_04",
            "student_id": "dev_usr_stu_03",
            "student_name": "Rohan Gupta",
            "roll_number": "24ECE205",
            "biometric_verified": False,
            "liveness_passed": False,
            "verification_method": "QR_ONLY",
            "confidence_score": None,
            "distance": None,
            "status": "Present",
            "marked_at": ts(days_offset=-6, hours_offset=0.3),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    # 5. Complaints across Hostel & Campus scopes covering Pending, Assigned, In Progress, Overdue (SLA), Resolved, Closed
    cmp_specs = [
        (
            "dev_cmp_01",
            ComplaintCreateRequest(
                title="Corridor ceiling light flickering on 2nd floor",
                description="Two LED tube lights outside Room H1-204 keep flickering at night.",
                category="Maintenance",
                priority="Medium",
                scope="Hostel",
                hostel="H1",
                location="H1 Second Floor Corridor",
            ),
            "dev_usr_stu_01",
            "Aarav Sharma",
            "Pending",
            None,
            None,
            24,
            ts(hours_offset=18),
            None,
            None,
            ts(hours_offset=-6),
        ),
        (
            "dev_cmp_02",
            ComplaintCreateRequest(
                title="Campus Wi-Fi packet loss in Lecture Hall LH-201",
                description="Access point disconnects students repeatedly during afternoon lab sessions.",
                category="IT",
                priority="High",
                scope="Campus",
                hostel=None,
                location="Academic Block LH-201",
            ),
            "dev_usr_stu_04",
            "Sneha Reddy",
            "Assigned",
            "dev_usr_staff_02",
            "Sunita Verma",
            24,
            ts(hours_offset=12),
            None,
            None,
            ts(hours_offset=-12),
        ),
        (
            "dev_cmp_03",
            ComplaintCreateRequest(
                title="Water cooler filtration cleaning required in H2",
                description="Third-floor drinking water cooler needs filter cartridge replacement.",
                category="Cleanliness",
                priority="High",
                scope="Hostel",
                hostel="H2",
                location="H2 Third Floor Wing",
            ),
            "dev_usr_stu_02",
            "Priya Patel",
            "In Progress",
            "dev_usr_hfac_h2",
            "Prof. Kavita Joshi",
            12,
            ts(hours_offset=6),
            "Technician scheduled for cartridge swap today.",
            None,
            ts(hours_offset=-6),
        ),
        (
            "dev_cmp_04",
            ComplaintCreateRequest(
                title="Linux terminal monitor flicker in Systems Lab B",
                description="Workstation #14 displays intermittent green horizontal scan lines.",
                category="Academic",
                priority="Medium",
                scope="Campus",
                hostel=None,
                location="CSE Systems Lab B",
            ),
            "dev_usr_stu_01",
            "Aarav Sharma",
            "Assigned",
            "dev_usr_lab_01",
            "Vikram Joshi",
            48,
            ts(hours_offset=36),
            "Assigned to Lab Assistant for DisplayPort cable & monitor swap.",
            None,
            ts(hours_offset=-12),
        ),
        (
            "dev_cmp_05",
            ComplaintCreateRequest(
                title="Blocked storm drain behind Mechanical Workshop",
                description="Standing rainwater near workshop entrance requires clearing.",
                category="Maintenance",
                priority="Urgent",
                scope="Campus",
                hostel=None,
                location="Mechanical Block East Gate",
            ),
            "dev_usr_stu_05",
            "Kabir Malhotra",
            "In Progress",
            "dev_usr_staff_01",
            "Manoj Tiwari",
            24,
            ts(hours_offset=-8),  # Intentionally past deadline to demonstrate Overdue SLA alert
            "Plumbing crew mobilized; pump clearance underway.",
            None,
            ts(days_offset=-2),
        ),
        (
            "dev_cmp_06",
            ComplaintCreateRequest(
                title="Oscilloscope probe calibration in ECE Lab",
                description="Channel-2 probe attenuation switch loose on Bench 4.",
                category="Academic",
                priority="Low",
                scope="Campus",
                hostel=None,
                location="ECE Instrumentation Lab",
            ),
            "dev_usr_stu_03",
            "Rohan Gupta",
            "Resolved",
            "dev_usr_lab_01",
            "Vikram Joshi",
            48,
            ts(days_offset=-1),
            "Replaced probe BNC collar and verified 1kHz square wave calibration.",
            ts(days_offset=-1, hours_offset=-2),
            ts(days_offset=-3),
        ),
        (
            "dev_cmp_07",
            ComplaintCreateRequest(
                title="Mess breakfast tea urn thermostat faulty",
                description="H1 dining hall beverage dispenser fails to heat properly.",
                category="Food",
                priority="High",
                scope="Hostel",
                hostel="H1",
                location="H1 Mess Dining Area",
            ),
            "dev_usr_stu_03",
            "Rohan Gupta",
            "Closed",
            "dev_usr_hfac_h1",
            "Dr. Suresh Iyer",
            6,
            ts(days_offset=-4),
            "Replaced heating coil and verified with mess supervisor.",
            ts(days_offset=-4, hours_offset=-1),
            ts(days_offset=-5),
        ),
    ]

    complaints: list[dict[str, Any]] = []
    for cid, c_req, by_id, by_name, c_status, ass_id, ass_name, sla_h, deadline, res_note, res_at, c_at in cmp_specs:
        history = [
            {
                "action": "Created",
                "actor_id": by_id,
                "actor_name": by_name,
                "actor_role": Role.STUDENT.value,
                "status": "Pending",
                "note": "Complaint filed by student",
                "timestamp": c_at,
            }
        ]
        if ass_id:
            history.append(
                {
                    "action": "Assigned",
                    "actor_id": "dev_usr_admin_01",
                    "actor_name": "Ananya Deshmukh",
                    "actor_role": Role.ADMIN.value,
                    "status": "Assigned" if c_status == "Assigned" else c_status,
                    "note": res_note or f"Assigned to {ass_name}",
                    "timestamp": ts(hours_offset=-5),
                }
            )
        complaints.append(
            {
                "id": cid,
                "title": c_req.title,
                "description": c_req.description,
                "category": c_req.category,
                "priority": c_req.priority,
                "scope": c_req.scope,
                "hostel": c_req.hostel,
                "location": c_req.location,
                "status": c_status,
                "created_by": by_id,
                "created_by_name": by_name,
                "assigned_to": ass_id,
                "assigned_to_name": ass_name,
                "sla_hours": sla_h,
                "sla_deadline": deadline,
                "resolution_notes": res_note,
                "history": history,
                "created_at": c_at,
                "updated_at": res_at or ts(hours_offset=-2),
                "resolved_at": res_at,
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    # 6. Notices (Academic, Examination, Hostel, Events, Placement)
    notice_specs = [
        (
            "dev_not_01",
            NoticeCreateRequest(
                title="Mid-Semester Examination Schedule Published (Demo)",
                content="Tentative theory timetable for Semester 4 and Semester 6 examinations starts next month. Verify course codes on the student portal.",
                category="Academic",
                target_roles=[Role.STUDENT, Role.TEACHER],
                hostel=None,
                pinned=True,
            ),
            "dev_usr_admin_01",
            "Ananya Deshmukh",
            Role.ADMIN.value,
            ts(days_offset=-2),
        ),
        (
            "dev_not_02",
            NoticeCreateRequest(
                title="H1 Hostel Solar Heater Maintenance Window",
                content="Hot water supply in H1 Wings A & B will pause Thursday 10:00-13:00 for preventive inspection.",
                category="Hostel",
                target_roles=[Role.STUDENT, Role.WARDEN, Role.HOSTEL_FACULTY],
                hostel="H1",
                pinned=False,
            ),
            "dev_usr_warden_h1",
            "Rajesh Kulkarni",
            Role.WARDEN.value,
            ts(days_offset=-1),
        ),
        (
            "dev_not_03",
            NoticeCreateRequest(
                title="Annual Campus Hackathon Orientation",
                content="Student teams may register for the internal 24-hour prototype showcase in Main Auditorium on Saturday at 09:30 AM.",
                category="Events",
                target_roles=[],
                hostel=None,
                pinned=False,
            ),
            "dev_usr_teacher_cs",
            "Dr. Arvind Menon",
            Role.TEACHER.value,
            ts(hours_offset=-14),
        ),
        (
            "dev_not_04",
            NoticeCreateRequest(
                title="Mock Placement Readiness Workshop",
                content="Students are reminded to update verified skill profiles before Friday's fictional readiness audit.",
                category="Placement",
                target_roles=[Role.STUDENT],
                hostel=None,
                pinned=False,
            ),
            "dev_usr_admin_01",
            "Ananya Deshmukh",
            Role.ADMIN.value,
            ts(days_offset=-3),
        ),
        (
            "dev_not_05",
            NoticeCreateRequest(
                title="Main Gate Biometric & Night Curfew Reminder",
                content="Ensure valid approved gate passes are presented to the Gate Guard when departing campus.",
                category="Urgent",
                target_roles=[],
                hostel=None,
                pinned=True,
            ),
            "dev_usr_admin_01",
            "Ananya Deshmukh",
            Role.ADMIN.value,
            ts(hours_offset=-5),
        ),
    ]
    notices: list[dict[str, Any]] = []
    for nid, n_req, by_id, by_name, by_role, c_at in notice_specs:
        notices.append(
            {
                "id": nid,
                "title": n_req.title,
                "content": n_req.content,
                "category": n_req.category,
                "target_roles": [r.value for r in n_req.target_roles],
                "hostel": n_req.hostel,
                "pinned": n_req.pinned,
                "created_by": by_id,
                "created_by_name": by_name,
                "created_by_role": by_role,
                "created_at": c_at,
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    # 7. Study Materials (External valid URLs only; zero fake uploaded files)
    mat_specs = [
        (
            "dev_mat_01",
            MaterialCreateRequest(
                title="Process Scheduling & Deadlocks Lecture Notes",
                subject="Operating Systems",
                semester="6",
                department="Computer Science & Engineering",
                description="External reference handout covering CPU scheduling algorithms and Banker's algorithm.",
                resource_type="Notes",
                external_url="https://example.org/materials/cs301-os-scheduling-notes",
            ),
            "dev_usr_teacher_cs",
            "Dr. Arvind Menon",
            Role.TEACHER.value,
            ts(days_offset=-5),
        ),
        (
            "dev_mat_02",
            MaterialCreateRequest(
                title="PostgreSQL & Indexing Lab Manual",
                subject="Database Management Systems",
                semester="6",
                department="Computer Science & Engineering",
                description="B-Tree and composite index exercises for DBMS Laboratory Session 4.",
                resource_type="PDF",
                external_url="https://example.org/materials/cs304l-dbms-lab-manual.pdf",
            ),
            "dev_usr_lab_01",
            "Vikram Joshi",
            Role.LAB_ASSISTANT.value,
            ts(days_offset=-3),
        ),
        (
            "dev_mat_03",
            MaterialCreateRequest(
                title="FFT & Digital Filter Design Slides",
                subject="Digital Signal Processing",
                semester="4",
                department="Electronics & Communication",
                description="Radix-2 Cooley-Tukey FFT derivation slides for EC204.",
                resource_type="Slides",
                external_url="https://example.org/materials/ec204-fft-slides",
            ),
            "dev_usr_teacher_ec",
            "Prof. Nandini Rao",
            Role.TEACHER.value,
            ts(days_offset=-2),
        ),
        (
            "dev_mat_04",
            MaterialCreateRequest(
                title="Python Official AsyncIO Documentation",
                subject="Computer Networks",
                semester="6",
                department="Computer Science & Engineering",
                description="Official reference guide for socket and async network programming.",
                resource_type="Link",
                external_url="https://docs.python.org/3/library/asyncio.html",
            ),
            "dev_usr_teacher_cs",
            "Dr. Arvind Menon",
            Role.TEACHER.value,
            ts(days_offset=-1),
        ),
    ]
    materials: list[dict[str, Any]] = []
    for mid, m_req, by_id, by_name, by_role, c_at in mat_specs:
        materials.append(
            {
                "id": mid,
                "title": m_req.title,
                "subject": m_req.subject,
                "semester": m_req.semester,
                "department": m_req.department,
                "description": m_req.description,
                "resource_type": m_req.resource_type,
                "external_url": m_req.external_url,
                "created_by": by_id,
                "created_by_name": by_name,
                "created_by_role": by_role,
                "created_at": c_at,
                "dev_seeded": True,
                "dev_seed_batch": DEV_SEED_TAG,
            }
        )

    # 8. Help-a-Friend (schema-supported metadata only; never generates real OTPs or SMS)
    help_inputs = [
        HelpRequestCreateRequest(
            friend_name="Rohan Gupta",
            friend_identifier="24ECE205",
            help_type="Parcel",
            details="Collect courier textbook parcel at Security Desk before 18:00.",
        ),
        HelpRequestCreateRequest(
            friend_name="Priya Patel",
            friend_identifier="24CSE102",
            help_type="Books",
            details="Return reference Compiler Design book to Central Library counter.",
        ),
        HelpRequestCreateRequest(
            friend_name="Kabir Malhotra",
            friend_identifier="24MEC304",
            help_type="Medical",
            details="Drop prescribed thermometer kit at H1 Warden desk.",
        ),
    ]
    help_requests = [
        {
            "id": "dev_help_01",
            "requester_id": "dev_usr_stu_01",
            "requester_name": "Aarav Sharma",
            "requester_roll": "24CSE101",
            "friend_name": help_inputs[0].friend_name,
            "friend_identifier": help_inputs[0].friend_identifier,
            "help_type": help_inputs[0].help_type,
            "details": help_inputs[0].details,
            "otp_hash": hash_value("DEV-SEED-NONUSABLE-01"),
            "otp_expires_at": ts(hours_offset=6),
            "attempts": 0,
            "max_attempts": 3,
            "status": "Pending OTP",
            "verified_at": None,
            "created_at": ts(hours_offset=-1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_help_02",
            "requester_id": "dev_usr_stu_04",
            "requester_name": "Sneha Reddy",
            "requester_roll": "24CSE108",
            "friend_name": help_inputs[1].friend_name,
            "friend_identifier": help_inputs[1].friend_identifier,
            "help_type": help_inputs[1].help_type,
            "details": help_inputs[1].details,
            "otp_hash": hash_value("DEV-SEED-NONUSABLE-02"),
            "otp_expires_at": ts(days_offset=-1),
            "attempts": 1,
            "max_attempts": 3,
            "status": "Verified",
            "verified_at": ts(days_offset=-1, hours_offset=-2),
            "created_at": ts(days_offset=-1, hours_offset=-4),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_help_03",
            "requester_id": "dev_usr_stu_02",
            "requester_name": "Priya Patel",
            "requester_roll": "24CSE102",
            "friend_name": help_inputs[2].friend_name,
            "friend_identifier": help_inputs[2].friend_identifier,
            "help_type": help_inputs[2].help_type,
            "details": help_inputs[2].details,
            "otp_hash": hash_value("DEV-SEED-NONUSABLE-03"),
            "otp_expires_at": ts(days_offset=-2),
            "attempts": 3,
            "max_attempts": 3,
            "status": "Expired",
            "verified_at": None,
            "created_at": ts(days_offset=-2, hours_offset=-3),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    # 9. Notifications & Activity Logs (interconnected audit trail)
    notifications = [
        {
            "id": "dev_ntf_01",
            "user_id": "dev_usr_stu_01",
            "title": "Complaint Assigned to Lab Assistant",
            "message": "Your Systems Lab B monitor complaint is assigned to Vikram Joshi.",
            "module": "complaints",
            "target_id": "dev_cmp_04",
            "read": False,
            "created_at": ts(hours_offset=-5),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_ntf_02",
            "user_id": "dev_usr_stu_03",
            "title": "Gate Pass Approved",
            "message": "Your gate pass to Regional Tech Hub Auditorium was approved by H1 Warden.",
            "module": "gatepasses",
            "target_id": "dev_gp_approved_h1",
            "read": False,
            "created_at": ts(hours_offset=-1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
        {
            "id": "dev_ntf_03",
            "user_id": "dev_usr_lab_01",
            "title": "Attendance Session Assigned",
            "message": "You were assigned as Lab Assistant for CS301 Operating Systems.",
            "module": "attendance",
            "target_id": "dev_asess_01",
            "read": False,
            "created_at": ts(hours_offset=-1),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        },
    ]

    activity_logs = [
        {
            "id": "dev_act_01",
            "user_id": "dev_usr_admin_01",
            "action": "SEED_DEV_DATASET",
            "module": "system",
            "summary": "Initialized cohesive development data for vidyapravah_dev.",
            "target_id": None,
            "timestamp": now.isoformat(),
            "dev_seeded": True,
            "dev_seed_batch": DEV_SEED_TAG,
        }
    ]

    return {
        "users": users,
        "skills": skills,
        "courses": courses,
        "placement_roles": placement_roles,
        "gate_passes": gate_passes,
        "qr_tokens": qr_tokens,
        "guard_logs": guard_logs,
        "attendance_sessions": attendance_sessions,
        "attendance_records": attendance_records,
        "complaints": complaints,
        "notices": notices,
        "materials": materials,
        "help_requests": help_requests,
        "notifications": notifications,
        "activity_logs": activity_logs,
    }


def _find_existing(repo: Any, doc: dict[str, Any], collection_name: str) -> dict[str, Any] | None:
    """Check idempotency by primary ID and unique secondary constraints."""
    by_id = repo.get_by_id(doc["id"])
    if by_id is not None:
        return by_id

    if collection_name == "users":
        existing = repo.find_one(filters={"email": doc["email"]})
        if existing is not None:
            return existing
        if doc.get("roll_number"):
            return repo.find_one(filters={"roll_number": doc["roll_number"]})
    elif collection_name == "skills":
        return repo.find_one(filters={"name": doc["name"]})
    elif collection_name == "qr_tokens":
        return repo.find_one(filters={"token_hash": doc["token_hash"]})
    elif collection_name == "attendance_records":
        return repo.find_one(
            filters={"session_id": doc["session_id"], "student_id": doc["student_id"]}
        )
    return None


def _validate_references(datasets: dict[str, list[dict[str, Any]]]) -> None:
    """Verify every foreign-key-style reference points to a valid record in the dataset."""
    user_ids = {u["id"] for u in datasets["users"]}
    skill_ids = {s["id"] for s in datasets["skills"]}
    course_ids = {c["id"] for c in datasets["courses"]}
    gp_ids = {g["id"] for g in datasets["gate_passes"]}
    sess_ids = {s["id"] for s in datasets["attendance_sessions"]}

    for u in datasets["users"]:
        for cid in u.get("completed_courses") or []:
            assert cid in course_ids, f"Unknown course ref {cid} on user {u['id']}"
    for r in datasets["placement_roles"]:
        assert r["created_by"] in user_ids
        for req in r["required_skills"]:
            assert req["skill_id"] in skill_ids, f"Unknown skill_id {req['skill_id']}"
    for gp in datasets["gate_passes"]:
        assert gp["student_id"] in user_ids
        if gp.get("decided_by"):
            assert gp["decided_by"] in user_ids
    for tok in datasets["qr_tokens"]:
        assert tok["gate_pass_id"] in gp_ids
        assert tok["student_id"] in user_ids
    for glog in datasets["guard_logs"]:
        assert glog["guard_id"] in user_ids
        if glog.get("gate_pass_id"):
            assert glog["gate_pass_id"] in gp_ids
    for sess in datasets["attendance_sessions"]:
        assert sess["created_by"] in user_ids
        if sess.get("assigned_to"):
            assert sess["assigned_to"] in user_ids
    for rec in datasets["attendance_records"]:
        assert rec["session_id"] in sess_ids
        assert rec["student_id"] in user_ids
    for cmp_doc in datasets["complaints"]:
        assert cmp_doc["created_by"] in user_ids
        if cmp_doc.get("assigned_to"):
            assert cmp_doc["assigned_to"] in user_ids
    for n in datasets["notices"]:
        assert n["created_by"] in user_ids
    for m in datasets["materials"]:
        assert m["created_by"] in user_ids
    for h in datasets["help_requests"]:
        assert h["requester_id"] in user_ids
    for ntf in datasets["notifications"]:
        assert ntf["user_id"] in user_ids


def run_seed(*, dry_run: bool, confirm: bool, target_db: str) -> int:
    if not dry_run and not confirm:
        print(
            "Refusing to run without an explicit mode flag. Pass '--dry-run' or '--confirm'.",
            file=sys.stderr,
        )
        return 1

    safe_db_name = validate_safety(target_db)
    dev_password = _resolve_dev_password(dry_run=dry_run)
    datasets = _build_seed_payloads(dev_password)
    _validate_references(datasets)

    db = mongo_manager.connect(db_name_override=safe_db_name)
    assert db.name == TARGET_DEV_DB and db.name != PROTECTED_PRODUCTION_DB
    repos = RepositoryRegistry(mongo_manager)

    repo_map = {
        "users": repos.users,
        "skills": repos.skills,
        "courses": repos.courses,
        "placement_roles": repos.placement_roles,
        "gate_passes": repos.gate_passes,
        "qr_tokens": repos.qr_tokens,
        "guard_logs": repos.guard_logs,
        "attendance_sessions": repos.attendance_sessions,
        "attendance_records": repos.attendance_records,
        "complaints": repos.complaints,
        "notices": repos.notices,
        "materials": repos.materials,
        "help_requests": repos.help_requests,
        "notifications": repos.notifications,
        "activity_logs": repos.activity_logs,
    }

    mode_label = "DRY-RUN (NO WRITES)" if dry_run else "LIVE SEED (--confirm)"
    print(f"\n=== VidyaPravah Development Seeder [{mode_label}] -> DB: {db.name} ===")

    total_inserted = 0
    total_skipped = 0
    total_failed = 0

    try:
        if not dry_run:
            repos.update_sla_policies(DEFAULT_SLA_POLICIES)

        for col_name, docs in datasets.items():
            repo = repo_map[col_name]
            inserted = 0
            skipped = 0
            failed = 0
            for doc in docs:
                try:
                    existing = _find_existing(repo, doc, col_name)
                    if existing is not None:
                        skipped += 1
                        continue
                    if not dry_run:
                        repo.insert(doc)
                    inserted += 1
                except Exception as exc:
                    failed += 1
                    print(f"[ERROR] {col_name} ({doc.get('id')}): {exc}", file=sys.stderr)

            total_inserted += inserted
            total_skipped += skipped
            total_failed += failed
            action_word = "would_insert" if dry_run else "inserted"
            print(
                f"  {col_name:<22} | {action_word}={inserted:<3} skipped={skipped:<3} failed={failed}"
            )

        print(
            f"\nSummary ({mode_label}): "
            f"{'would_insert' if dry_run else 'inserted'}={total_inserted}, "
            f"skipped={total_skipped}, failed={total_failed}"
        )
        print("Biometric collections untouched: biometric_enrollments=0, liveness_challenges=0")
        print("Active QR tokens seeded: qr_tokens(Active)=0, attendance_tokens(Active)=0")
        return 0 if total_failed == 0 else 1
    finally:
        mongo_manager.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safe, idempotent VidyaPravah development data seeder (vidyapravah_dev only)."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and simulate seeding without modifying MongoDB.",
    )
    mode_group.add_argument(
        "--confirm",
        action="store_true",
        help="Explicitly confirm inserting development records into vidyapravah_dev.",
    )
    parser.add_argument(
        "--db",
        default=TARGET_DEV_DB,
        help=f"Target database name (only '{TARGET_DEV_DB}' is permitted).",
    )
    args = parser.parse_args()
    return run_seed(dry_run=args.dry_run, confirm=args.confirm, target_db=args.db)


if __name__ == "__main__":
    raise SystemExit(main())
