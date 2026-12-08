"""Attendance session, token, record, and biometric metadata models."""

from __future__ import annotations

from typing import TypedDict


class AttendanceSessionDocument(TypedDict, total=False):
    id: str
    subject: str
    course_code: str
    department: str
    semester: str
    room: str | None
    created_by: str
    created_by_name: str
    status: str
    token_ttl_seconds: int
    created_at: str
    closed_at: str | None


class AttendanceTokenDocument(TypedDict, total=False):
    id: str
    session_id: str
    token: str
    issued_at: str
    expires_at: str
    active: bool


class AttendanceRecordDocument(TypedDict, total=False):
    id: str
    session_id: str
    student_id: str
    student_name: str
    roll_number: str | None
    token_id: str
    biometric_verified: bool
    liveness_passed: bool
    confidence_score: float | None
    status: str
    marked_at: str


class BiometricEnrollmentDocument(TypedDict, total=False):
    id: str
    student_id: str
    consent_given: bool
    consent_timestamp: str | None
    enrollment_status: str
    descriptor_version: str | None
    model_name: str | None
    updated_at: str
