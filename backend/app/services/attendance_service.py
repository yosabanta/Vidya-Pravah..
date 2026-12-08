"""Attendance session management, Segno rotating QR tokens, verified check-in, fallback, and CSV export."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta
from typing import Any

from app.core.biometrics import decrypt_token_for_display, encrypt_token_for_display
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import ATTENDANCE_CONDUCTOR_ROLES, Role
from app.core.qr import generate_qr_data_uri, generate_qr_svg
from app.core.security import generate_opaque_token, hash_value, utc_now
from app.repositories import RepositoryRegistry
from app.schemas.attendance import (
    AttendanceCheckInRequest,
    AttendanceSessionCreateRequest,
    ManualAttendanceMarkRequest,
)
from app.services.activity_helper import record_activity


def _csv_safe(value: Any) -> str:
    """Neutralize spreadsheet formula prefixes (=, +, -, @) per CSV safety best practices."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


class AttendanceService:
    """Handles classroom/lab attendance sessions, hashed rotating QR tokens, biometric receipts, and CSV export."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def _issue_token_for_session(self, session_doc: dict[str, Any]) -> dict[str, Any]:
        existing_tokens = self.repos.attendance_tokens.find_many(
            filters={"session_id": session_doc["id"], "active": True}
        )
        for tok in existing_tokens:
            self.repos.attendance_tokens.update_by_id(tok["id"], {"active": False})

        now = utc_now()
        ttl = int(session_doc.get("token_ttl_seconds") or 30)
        token_id = f"atok_{generate_opaque_token(8)}"
        raw_token = f"VP-ATT-{generate_opaque_token(18)}"
        return self.repos.attendance_tokens.insert(
            {
                "id": token_id,
                "session_id": session_doc["id"],
                "token_hash": hash_value(raw_token),
                "token_preview": f"{raw_token[:11]}...",
                "token_ciphertext": encrypt_token_for_display(raw_token, context_id=token_id),
                "issued_at": now.isoformat(),
                "expires_at": (now + timedelta(seconds=ttl)).isoformat(),
                "active": True,
            }
        )

    def _decrypt_att_token(self, tok_doc: dict[str, Any]) -> dict[str, Any]:
        raw = None
        if tok_doc.get("token_ciphertext"):
            raw = decrypt_token_for_display(tok_doc["token_ciphertext"], context_id=tok_doc["id"])
        elif tok_doc.get("token"):
            raw = tok_doc["token"]
        return {
            "id": tok_doc["id"],
            "session_id": tok_doc["session_id"],
            "token": raw,
            "token_preview": tok_doc.get("token_preview"),
            "issued_at": tok_doc["issued_at"],
            "expires_at": tok_doc["expires_at"],
            "active": bool(tok_doc.get("active")),
        }

    def _serialize_session(
        self, session_doc: dict[str, Any], include_active_token: bool
    ) -> dict[str, Any]:
        active_token = None
        if include_active_token and session_doc.get("status") == "Active":
            tok = self.repos.attendance_tokens.find_one(
                filters={"session_id": session_doc["id"], "active": True}
            )
            if tok is not None:
                try:
                    if utc_now() > datetime.fromisoformat(tok["expires_at"]):
                        self.repos.attendance_tokens.update_by_id(tok["id"], {"active": False})
                        tok = None
                except ValueError:
                    tok = None
            if tok is not None:
                active_token = self._decrypt_att_token(tok)

        present_count = self.repos.attendance_records.count(
            filters={"session_id": session_doc["id"]}
        )
        return {
            **session_doc,
            "active_token": active_token,
            "present_count": present_count,
        }

    def create_session(
        self, actor: dict[str, Any], payload: AttendanceSessionCreateRequest
    ) -> dict[str, Any]:
        if actor["role"] not in {r.value for r in ATTENDANCE_CONDUCTOR_ROLES}:
            raise ForbiddenError("Only Teachers, Lab Assistants, or Admins can start attendance sessions")

        assigned_to = None
        assigned_to_name = None
        if payload.assigned_to:
            target = self.repos.users.get_by_id(payload.assigned_to)
            if target is None or target.get("role") not in {
                Role.TEACHER.value,
                Role.LAB_ASSISTANT.value,
                Role.ADMIN.value,
            }:
                raise ValueError("Assigned conductor must be a valid Teacher, Lab Assistant, or Admin.")
            assigned_to = target["id"]
            assigned_to_name = target["name"]

        now = utc_now().isoformat()
        session_doc = self.repos.attendance_sessions.insert(
            {
                "subject": payload.subject,
                "course_code": payload.course_code,
                "department": payload.department,
                "semester": payload.semester,
                "room": payload.room,
                "created_by": actor["id"],
                "created_by_name": actor["name"],
                "assigned_to": assigned_to,
                "assigned_to_name": assigned_to_name,
                "attendance_mode": payload.attendance_mode,
                "allow_qr_fallback": payload.allow_qr_fallback,
                "status": "Active",
                "token_ttl_seconds": payload.token_ttl_seconds,
                "created_at": now,
                "closed_at": None,
            }
        )
        self._issue_token_for_session(session_doc)
        record_activity(
            self.repos,
            actor["id"],
            action="START_ATTENDANCE_SESSION",
            module="attendance",
            summary=f"Started attendance session for {session_doc['subject']}",
            target_id=session_doc["id"],
        )
        return self._serialize_session(session_doc, include_active_token=True)

    def list_sessions(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        role = actor["role"]
        if role == Role.ADMIN.value:
            docs = self.repos.attendance_sessions.find_many(sort_key="created_at", reverse=True)
            return [self._serialize_session(s, include_active_token=True) for s in docs]

        if role == Role.TEACHER.value:
            docs = self.repos.attendance_sessions.find_many(
                predicate=lambda s: s.get("created_by") == actor["id"] or s.get("assigned_to") == actor["id"],
                sort_key="created_at",
                reverse=True,
            )
            return [self._serialize_session(s, include_active_token=True) for s in docs]

        if role == Role.LAB_ASSISTANT.value:
            docs = self.repos.attendance_sessions.find_many(
                predicate=lambda s: s.get("created_by") == actor["id"] or s.get("assigned_to") == actor["id"],
                sort_key="created_at",
                reverse=True,
            )
            return [self._serialize_session(s, include_active_token=True) for s in docs]

        if role == Role.STUDENT.value:
            docs = self.repos.attendance_sessions.find_many(sort_key="created_at", reverse=True)
            return [self._serialize_session(s, include_active_token=False) for s in docs]

        raise ForbiddenError("Your role cannot access attendance sessions")

    def _require_conductor_or_admin(self, actor: dict[str, Any], session_id: str) -> dict[str, Any]:
        doc = self.repos.attendance_sessions.get_by_id(session_id)
        if doc is None:
            raise NotFoundError("Attendance session not found")
        if actor["role"] == Role.ADMIN.value:
            return doc
        if actor["role"] in {Role.TEACHER.value, Role.LAB_ASSISTANT.value}:
            if doc.get("created_by") == actor["id"] or doc.get("assigned_to") == actor["id"]:
                return doc
        raise ForbiddenError("You can only manage attendance sessions created by or assigned to you")

    def rotate_token(self, actor: dict[str, Any], session_id: str) -> dict[str, Any]:
        session_doc = self._require_conductor_or_admin(actor, session_id)
        if session_doc.get("status") != "Active":
            raise ConflictError("Cannot rotate token for a closed attendance session")
        self._issue_token_for_session(session_doc)
        return self._serialize_session(session_doc, include_active_token=True)

    def get_session_qr(self, actor: dict[str, Any], session_id: str) -> dict[str, Any]:
        """Generate Segno SVG QR image for the active rotating session token."""
        session_doc = self._require_conductor_or_admin(actor, session_id)
        if session_doc.get("status") != "Active":
            raise ConflictError("Attendance session is closed")
        serialized = self._serialize_session(session_doc, include_active_token=True)
        tok = serialized.get("active_token")
        if tok is None or not tok.get("token"):
            tok_doc = self._issue_token_for_session(session_doc)
            tok = self._decrypt_att_token(tok_doc)
        raw_token = tok["token"]
        return {
            "session_id": session_doc["id"],
            "token": raw_token,
            "expires_at": tok["expires_at"],
            "ttl_seconds": int(session_doc.get("token_ttl_seconds") or 30),
            "qr_svg": generate_qr_svg(raw_token),
            "qr_data_uri": generate_qr_data_uri(raw_token),
        }

    def close_session(self, actor: dict[str, Any], session_id: str) -> dict[str, Any]:
        session_doc = self._require_conductor_or_admin(actor, session_id)
        if session_doc.get("status") == "Closed":
            return self._serialize_session(session_doc, include_active_token=False)
        for tok in self.repos.attendance_tokens.find_many(
            filters={"session_id": session_id, "active": True}
        ):
            self.repos.attendance_tokens.update_by_id(tok["id"], {"active": False})
        updated = self.repos.attendance_sessions.update_by_id(
            session_id, {"status": "Closed", "closed_at": utc_now().isoformat()}
        )
        return self._serialize_session(updated, include_active_token=False)

    def _find_token_by_raw(self, raw_code: str) -> dict[str, Any] | None:
        return self.repos.attendance_tokens.find_one(filters={"token_hash": hash_value(raw_code)})

    def validate_token(self, actor: dict[str, Any], raw_token: str) -> dict[str, Any]:
        """Validate whether a scanned attendance session token is currently active."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students validate attendance check-in tokens")
        code = (raw_token or "").strip()
        tok = self._find_token_by_raw(code)
        if tok is None:
            return {"ok": False, "error": "Invalid attendance session token."}
        if not tok.get("active"):
            return {"ok": False, "error": "This attendance QR token has rotated or is no longer active."}
        try:
            if utc_now() > datetime.fromisoformat(tok["expires_at"]):
                self.repos.attendance_tokens.update_by_id(tok["id"], {"active": False})
                return {"ok": False, "error": "This attendance QR token has expired. Scan the refreshed QR."}
        except ValueError:
            return {"ok": False, "error": "Invalid token expiry state."}
        session_doc = self.repos.attendance_sessions.get_by_id(tok["session_id"])
        if session_doc is None or session_doc.get("status") != "Active":
            return {"ok": False, "error": "This attendance session is closed."}

        enrollment = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        is_enrolled = bool(
            enrollment
            and enrollment.get("consent_given")
            and enrollment.get("enrollment_status") == "Enrolled"
            and enrollment.get("encrypted_embedding")
        )
        return {
            "ok": True,
            "session": self._serialize_session(session_doc, include_active_token=False),
            "biometric_enrolled": is_enrolled,
            "requires_biometric": (
                session_doc.get("attendance_mode", "BIOMETRIC_AND_QR") == "BIOMETRIC_AND_QR"
                and (is_enrolled or not session_doc.get("allow_qr_fallback", True))
            ),
        }

    def check_in(
        self, actor: dict[str, Any], payload: AttendanceCheckInRequest
    ) -> dict[str, Any]:
        """Mark attendance after server-side token, biometric receipt / authorized fallback, and duplicate checks."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may check in to attendance sessions")

        raw_token = payload.token.strip()
        tok = self._find_token_by_raw(raw_token)
        if tok is None:
            raise AppError(
                "Invalid attendance session QR token",
                status_code=400,
                code="INVALID_ATTENDANCE_TOKEN",
            )

        if not tok.get("active"):
            raise AppError(
                "This attendance QR token has rotated or is no longer active",
                status_code=400,
                code="INACTIVE_ATTENDANCE_TOKEN",
            )

        now = utc_now()
        try:
            if now > datetime.fromisoformat(tok["expires_at"]):
                self.repos.attendance_tokens.update_by_id(tok["id"], {"active": False})
                raise AppError(
                    "Attendance QR token has expired. Scan the current rotating QR.",
                    status_code=400,
                    code="EXPIRED_ATTENDANCE_TOKEN",
                )
        except ValueError as exc:
            raise AppError("Malformed attendance token expiry", status_code=400) from exc

        session_doc = self.repos.attendance_sessions.get_by_id(tok["session_id"])
        if session_doc is None or session_doc.get("status") != "Active":
            raise ConflictError("Attendance session is closed")

        enrollment = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        is_enrolled = bool(
            enrollment
            and enrollment.get("consent_given")
            and enrollment.get("enrollment_status") == "Enrolled"
            and enrollment.get("encrypted_embedding")
        )

        biometric_verified = False
        liveness_passed = False
        confidence_score = None
        distance = None
        method = "QR_ONLY"

        if payload.verification_receipt_id:
            receipt = self.repos.liveness_challenges.find_one_and_update_atomic(
                {
                    "id": payload.verification_receipt_id,
                    "student_id": actor["id"],
                    "status": "VerifiedReceipt",
                },
                {"status": "ReceiptUsed", "used_at": now.isoformat()},
            )
            if receipt is None:
                raise ForbiddenError(
                    "Invalid, already-used, or unauthorized biometric verification receipt."
                )
            try:
                if now > datetime.fromisoformat(receipt["expires_at"]):
                    raise AppError(
                        "Biometric verification receipt expired. Re-verify face & blink challenge.",
                        status_code=400,
                        code="BIOMETRIC_RECEIPT_EXPIRED",
                    )
            except ValueError as exc:
                raise AppError("Malformed verification receipt expiry", status_code=400) from exc

            biometric_verified = True
            liveness_passed = True
            confidence_score = float(receipt.get("cosine_similarity", 0.0))
            distance = float(receipt.get("distance", 0.0))
            method = "BIOMETRIC_LIVENESS_QR"
        else:
            session_mode = session_doc.get("attendance_mode", "BIOMETRIC_AND_QR")
            allow_fallback = bool(session_doc.get("allow_qr_fallback", True))
            if session_mode == "BIOMETRIC_AND_QR":
                if is_enrolled:
                    raise ForbiddenError(
                        "Biometric face & blink verification is required for your enrolled account."
                    )
                if not allow_fallback:
                    raise ForbiddenError(
                        "This session requires biometric enrollment and verification."
                    )
                method = "QR_FALLBACK"

        existing = self.repos.attendance_records.find_one(
            filters={"session_id": session_doc["id"], "student_id": actor["id"]}
        )
        if existing is not None:
            raise ConflictError(
                "Duplicate attendance prevented: you have already marked attendance for this session",
                code="DUPLICATE_ATTENDANCE",
            )

        record = self.repos.attendance_records.insert(
            {
                "session_id": session_doc["id"],
                "student_id": actor["id"],
                "student_name": actor["name"],
                "roll_number": actor.get("roll_number"),
                "token_id": tok["id"],
                "biometric_verified": biometric_verified,
                "liveness_passed": liveness_passed,
                "verification_method": method,
                "confidence_score": confidence_score,
                "distance": distance,
                "status": "Present",
                "marked_at": now.isoformat(),
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="ATTENDANCE_CHECKIN",
            module="attendance",
            summary=f"Marked Present for {session_doc['subject']} ({method})",
            target_id=session_doc["id"],
        )
        return record

    def manual_mark_attendance(
        self, actor: dict[str, Any], session_id: str, payload: ManualAttendanceMarkRequest
    ) -> dict[str, Any]:
        """Authorized fallback: Teacher, assigned Lab Assistant, or Admin marks a student present manually."""
        session_doc = self._require_conductor_or_admin(actor, session_id)
        if session_doc.get("status") != "Active":
            raise ConflictError("Cannot mark manual attendance for a closed session")

        student = self.repos.users.get_by_id(payload.student_id)
        if student is None or student.get("role") != Role.STUDENT.value:
            raise NotFoundError("Target student account not found")

        existing = self.repos.attendance_records.find_one(
            filters={"session_id": session_id, "student_id": student["id"]}
        )
        if existing is not None:
            raise ConflictError("Student is already marked present for this session")

        now = utc_now().isoformat()
        record = self.repos.attendance_records.insert(
            {
                "session_id": session_id,
                "student_id": student["id"],
                "student_name": student["name"],
                "roll_number": student.get("roll_number"),
                "token_id": "MANUAL",
                "biometric_verified": False,
                "liveness_passed": False,
                "verification_method": "MANUAL_VERIFIED",
                "confidence_score": None,
                "distance": None,
                "marked_by": actor["id"],
                "manual_note": payload.note,
                "status": "Present",
                "marked_at": now,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="ATTENDANCE_MANUAL_MARK",
            module="attendance",
            summary=f"Manually verified attendance for {student['name']} in {session_doc['subject']}",
            target_id=session_id,
        )
        return record

    def list_my_records(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Student attendance history is for student accounts")
        return self.repos.attendance_records.find_many(
            filters={"student_id": actor["id"]}, sort_key="marked_at", reverse=True
        )

    def get_session_records(self, actor: dict[str, Any], session_id: str) -> list[dict[str, Any]]:
        self._require_conductor_or_admin(actor, session_id)
        return self.repos.attendance_records.find_many(
            filters={"session_id": session_id}, sort_key="marked_at"
        )

    def export_session_csv(self, actor: dict[str, Any], session_id: str) -> tuple[str, str]:
        session_doc = self._require_conductor_or_admin(actor, session_id)
        records = self.repos.attendance_records.find_many(
            filters={"session_id": session_id}, sort_key="marked_at"
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Record ID",
                "Session ID",
                "Subject",
                "Course Code",
                "Student Name",
                "Roll Number",
                "Status",
                "Verification Method",
                "Biometric Verified",
                "Liveness Passed",
                "Marked At",
            ]
        )
        for rec in records:
            writer.writerow(
                [
                    _csv_safe(rec["id"]),
                    _csv_safe(session_doc["id"]),
                    _csv_safe(session_doc["subject"]),
                    _csv_safe(session_doc["course_code"]),
                    _csv_safe(rec["student_name"]),
                    _csv_safe(rec.get("roll_number") or ""),
                    _csv_safe(rec["status"]),
                    _csv_safe(rec.get("verification_method", "BIOMETRIC_LIVENESS_QR")),
                    _csv_safe(rec["biometric_verified"]),
                    _csv_safe(rec["liveness_passed"]),
                    _csv_safe(rec["marked_at"]),
                ]
            )
        safe_code = "".join(ch for ch in session_doc["course_code"] if ch.isalnum() or ch in "-_")
        filename = f"attendance_{safe_code or session_id}_{session_id[:8]}.csv"
        return buf.getvalue(), filename
