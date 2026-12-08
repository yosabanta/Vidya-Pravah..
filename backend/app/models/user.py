"""User document model definition."""

from __future__ import annotations

from typing import TypedDict


class UserDocument(TypedDict, total=False):
    id: str
    name: str
    email: str
    password_hash: str
    role: str
    status: str
    hostel: str | None
    room_number: str | None
    roll_number: str | None
    registration_number: str | None
    employee_id: str | None
    department: str | None
    semester: str | None
    cgpa: float | None
    phone: str | None
    skills: list[str]
    completed_courses: list[str]
    biometric_enrolled: bool
    biometric_consent: bool
    created_at: str
    updated_at: str
