"""Gate pass, QR token, and guard verification log document models."""

from __future__ import annotations

from typing import TypedDict


class GatePassDocument(TypedDict, total=False):
    id: str
    student_id: str
    student_name: str
    roll_number: str | None
    hostel: str
    reason: str
    destination: str
    pass_type: str
    departure_time: str
    expected_return_time: str
    emergency_contact: str | None
    status: str
    decided_by: str | None
    decided_by_name: str | None
    decision_note: str | None
    decided_at: str | None
    qr_token_id: str | None
    created_at: str
    updated_at: str


class GatePassTokenDocument(TypedDict, total=False):
    id: str
    gate_pass_id: str
    student_id: str
    token: str
    status: str
    issued_at: str
    expires_at: str
    used_at: str | None
    verified_by: str | None


class GuardLogDocument(TypedDict, total=False):
    id: str
    token_preview: str
    gate_pass_id: str | None
    student_id: str | None
    student_name: str | None
    hostel: str | None
    guard_id: str
    guard_name: str
    result: str
    message: str
    timestamp: str
