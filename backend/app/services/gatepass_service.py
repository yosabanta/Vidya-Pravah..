"""Gate pass lifecycle, hostel H1/H2 isolation, hashed single-use token issue, Segno QR, and atomic guard verification."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.core.biometrics import decrypt_token_for_display, encrypt_token_for_display
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import GATEPASS_DECIDER_ROLES, HOSTEL_SCOPE_ROLES, Role
from app.core.qr import generate_qr_data_uri, generate_qr_svg
from app.core.rate_limit import rate_limiter
from app.core.security import generate_opaque_token, hash_value, utc_now
from app.repositories import RepositoryRegistry
from app.schemas.gatepass import (
    GatePassCreateRequest,
    GatePassDecisionRequest,
    GatePassRevokeRequest,
    GatePassVerifyRequest,
)
from app.services.activity_helper import create_notification, record_activity


class GatePassService:
    """Manages hostel gate passes, hashed/encrypted Segno QR tokens, and atomic guard scan audit logs."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def _decrypt_token_if_allowed(self, token_doc: dict[str, Any], reveal_token: bool) -> dict[str, Any]:
        clean_tok = {
            "id": token_doc["id"],
            "gate_pass_id": token_doc["gate_pass_id"],
            "student_id": token_doc["student_id"],
            "token": None,
            "token_preview": token_doc.get("token_preview"),
            "status": token_doc["status"],
            "issued_at": token_doc["issued_at"],
            "expires_at": token_doc["expires_at"],
            "used_at": token_doc.get("used_at"),
            "revoked_at": token_doc.get("revoked_at"),
        }
        if reveal_token:
            ciphertext = token_doc.get("token_ciphertext")
            if ciphertext:
                clean_tok["token"] = decrypt_token_for_display(ciphertext, context_id=token_doc["id"])
            elif token_doc.get("token"):
                clean_tok["token"] = token_doc["token"]
        return clean_tok

    def _serialize_pass(
        self,
        pass_doc: dict[str, Any],
        include_token: bool = True,
        reveal_raw_token: bool = True,
    ) -> dict[str, Any]:
        result = dict(pass_doc)
        token_out = None
        if include_token and pass_doc.get("qr_token_id"):
            token_doc = self.repos.qr_tokens.get_by_id(pass_doc["qr_token_id"])
            if token_doc and token_doc.get("status") == "Active":
                try:
                    if utc_now() > datetime.fromisoformat(token_doc["expires_at"]):
                        token_doc = self.repos.qr_tokens.update_by_id(
                            token_doc["id"], {"status": "Expired"}
                        )
                except ValueError:
                    pass
            if token_doc is not None:
                token_out = self._decrypt_token_if_allowed(token_doc, reveal_token=reveal_raw_token)
        result["qr_token"] = token_out
        return result

    def _can_view_pass(self, actor: dict[str, Any], pass_doc: dict[str, Any]) -> bool:
        role = actor["role"]
        if role == Role.ADMIN.value:
            return True
        if role == Role.STUDENT.value:
            return pass_doc.get("student_id") == actor["id"]
        if role in {r.value for r in HOSTEL_SCOPE_ROLES}:
            return bool(actor.get("hostel")) and pass_doc.get("hostel") == actor.get("hostel")
        return False

    def create_pass(self, actor: dict[str, Any], payload: GatePassCreateRequest) -> dict[str, Any]:
        """Submit a new hostel gate pass request as an authenticated Hosteler Student."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may request gate passes")

        hostel = payload.hostel or actor.get("hostel")
        if hostel not in {"H1", "H2"}:
            raise ValueError("Student hostel ('H1' or 'H2') is required for gate pass applications")

        now = utc_now().isoformat()
        doc = self.repos.gate_passes.insert(
            {
                "student_id": actor["id"],
                "student_name": actor["name"],
                "roll_number": actor.get("roll_number"),
                "hostel": hostel,
                "reason": payload.reason,
                "destination": payload.destination,
                "pass_type": payload.pass_type,
                "departure_time": payload.departure_time,
                "expected_return_time": payload.expected_return_time,
                "emergency_contact": payload.emergency_contact or actor.get("phone"),
                "status": "Pending",
                "decided_by": None,
                "decided_by_name": None,
                "decision_note": None,
                "decided_at": None,
                "qr_token_id": None,
                "created_at": now,
                "updated_at": now,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="REQUEST_GATEPASS",
            module="gatepasses",
            summary=f"Requested {doc['pass_type']} gate pass to {doc['destination']}",
            target_id=doc["id"],
        )
        return self._serialize_pass(doc)

    def list_passes(
        self, actor: dict[str, Any], status_filter: str | None = None
    ) -> list[dict[str, Any]]:
        """List gate passes authorized for the actor (strictly isolated by hostel for Wardens)."""
        if actor["role"] not in {
            Role.STUDENT.value,
            Role.ADMIN.value,
            Role.WARDEN.value,
            Role.HOSTEL_FACULTY.value,
        }:
            raise ForbiddenError("Your role cannot list gate pass applications")

        docs = self.repos.gate_passes.find_many(
            predicate=lambda p: (
                self._can_view_pass(actor, p)
                and (not status_filter or p.get("status") == status_filter)
            ),
            sort_key="created_at",
            reverse=True,
        )
        return [self._serialize_pass(p) for p in docs]

    def get_pass(self, actor: dict[str, Any], pass_id: str) -> dict[str, Any]:
        """Fetch gate pass detail if authorized."""
        doc = self.repos.gate_passes.get_by_id(pass_id)
        if doc is None:
            raise NotFoundError("Gate pass not found")
        if not self._can_view_pass(actor, doc):
            raise ForbiddenError("Access denied to this gate pass")
        return self._serialize_pass(doc)

    def get_pass_qr_image(self, actor: dict[str, Any], pass_id: str) -> dict[str, Any]:
        """Render a Segno SVG QR image encoding strictly the opaque backend token."""
        doc = self.repos.gate_passes.get_by_id(pass_id)
        if doc is None:
            raise NotFoundError("Gate pass not found")
        if not self._can_view_pass(actor, doc):
            raise ForbiddenError("Access denied to this gate pass QR")
        if doc.get("status") != "Approved" or not doc.get("qr_token_id"):
            raise ConflictError(
                f"QR code is only available for Approved gate passes (current status: {doc.get('status')})."
            )

        serialized = self._serialize_pass(doc, include_token=True, reveal_raw_token=True)
        token_info = serialized.get("qr_token")
        if not token_info or not token_info.get("token"):
            raise ConflictError("Gate pass QR token is unavailable.")
        if token_info["status"] != "Active":
            raise ConflictError(f"Gate pass QR token is {token_info['status']}.")

        raw_token = token_info["token"]
        return {
            "gate_pass_id": doc["id"],
            "token": raw_token,
            "status": token_info["status"],
            "expires_at": token_info["expires_at"],
            "qr_svg": generate_qr_svg(raw_token),
            "qr_data_uri": generate_qr_data_uri(raw_token),
        }

    def decide_pass(
        self, actor: dict[str, Any], pass_id: str, payload: GatePassDecisionRequest
    ) -> dict[str, Any]:
        """Approve or reject a Pending gate pass with strict hostel scope enforcement."""
        if actor["role"] not in {r.value for r in GATEPASS_DECIDER_ROLES}:
            raise ForbiddenError("Only Wardens, Hostel Faculty, or Administrators can decide gate passes")

        doc = self.repos.gate_passes.get_by_id(pass_id)
        if doc is None:
            raise NotFoundError("Gate pass not found")

        if actor["role"] in {r.value for r in HOSTEL_SCOPE_ROLES}:
            if not actor.get("hostel") or doc.get("hostel") != actor.get("hostel"):
                raise ForbiddenError(
                    f"Hostel isolation violation: cannot manage passes for {doc.get('hostel')}"
                )

        if doc.get("status") != "Pending":
            raise ConflictError(f"Gate pass has already been decided ({doc.get('status')})")

        now = utc_now()
        updates: dict[str, Any] = {
            "status": payload.decision,
            "decided_by": actor["id"],
            "decided_by_name": actor["name"],
            "decision_note": payload.note,
            "decided_at": now.isoformat(),
            "updated_at": now.isoformat(),
        }

        if payload.decision == "Approved":
            raw_token = f"VP-GP-{generate_opaque_token(24)}"
            token_id = f"qrt_{generate_opaque_token(8)}"
            token_doc = self.repos.qr_tokens.insert(
                {
                    "id": token_id,
                    "gate_pass_id": pass_id,
                    "student_id": doc["student_id"],
                    "token_hash": hash_value(raw_token),
                    "token_preview": f"{raw_token[:10]}...",
                    "token_ciphertext": encrypt_token_for_display(raw_token, context_id=token_id),
                    "status": "Active",
                    "issued_at": now.isoformat(),
                    "expires_at": (now + timedelta(hours=payload.token_ttl_hours)).isoformat(),
                    "used_at": None,
                    "verified_by": None,
                    "revoked_at": None,
                }
            )
            updates["qr_token_id"] = token_doc["id"]

        updated = self.repos.gate_passes.update_by_id(pass_id, updates)
        create_notification(
            self.repos,
            doc["student_id"],
            title=f"Gate Pass {payload.decision}",
            message=f"Your gate pass to {doc['destination']} was {payload.decision.lower()}",
            module="gatepasses",
            target_id=pass_id,
        )
        record_activity(
            self.repos,
            actor["id"],
            action=f"GATEPASS_{payload.decision.upper()}",
            module="gatepasses",
            summary=f"{payload.decision} gate pass for {doc['student_name']} ({doc['hostel']})",
            target_id=pass_id,
        )
        return self._serialize_pass(updated)

    def revoke_pass(
        self, actor: dict[str, Any], pass_id: str, payload: GatePassRevokeRequest
    ) -> dict[str, Any]:
        """Revoke an Approved gate pass and invalidate its QR token immediately."""
        if actor["role"] not in {r.value for r in GATEPASS_DECIDER_ROLES}:
            raise ForbiddenError("Only Wardens, Hostel Faculty, or Administrators can revoke gate passes")

        doc = self.repos.gate_passes.get_by_id(pass_id)
        if doc is None:
            raise NotFoundError("Gate pass not found")

        if actor["role"] in {r.value for r in HOSTEL_SCOPE_ROLES}:
            if not actor.get("hostel") or doc.get("hostel") != actor.get("hostel"):
                raise ForbiddenError(
                    f"Hostel isolation violation: cannot revoke passes for {doc.get('hostel')}"
                )

        if doc.get("status") in {"Used", "Rejected", "Expired", "Revoked"}:
            raise ConflictError(f"Gate pass cannot be revoked in state '{doc.get('status')}'")

        now_iso = utc_now().isoformat()
        if doc.get("qr_token_id"):
            self.repos.qr_tokens.update_by_id(
                doc["qr_token_id"],
                {
                    "status": "Revoked",
                    "revoked_at": now_iso,
                    "revoked_by": actor["id"],
                },
            )
        updated = self.repos.gate_passes.update_by_id(
            pass_id,
            {
                "status": "Revoked",
                "decision_note": payload.reason,
                "updated_at": now_iso,
            },
        )
        create_notification(
            self.repos,
            doc["student_id"],
            title="Gate Pass Revoked",
            message=f"Your gate pass to {doc['destination']} was revoked: {payload.reason}",
            module="gatepasses",
            target_id=pass_id,
        )
        record_activity(
            self.repos,
            actor["id"],
            action="GATEPASS_REVOKED",
            module="gatepasses",
            summary=f"Revoked gate pass {pass_id} ({payload.reason})",
            target_id=pass_id,
        )
        return self._serialize_pass(updated)

    def _log_scan(
        self,
        actor: dict[str, Any],
        preview: str,
        result: str,
        message: str,
        pass_doc: dict[str, Any] | None = None,
        token_doc: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.repos.guard_logs.insert(
            {
                "token_preview": preview,
                "gate_pass_id": (
                    pass_doc["id"]
                    if pass_doc
                    else (token_doc.get("gate_pass_id") if token_doc else None)
                ),
                "student_id": (
                    pass_doc["student_id"]
                    if pass_doc
                    else (token_doc.get("student_id") if token_doc else None)
                ),
                "student_name": pass_doc.get("student_name") if pass_doc else None,
                "hostel": pass_doc.get("hostel") if pass_doc else None,
                "guard_id": actor["id"],
                "guard_name": actor["name"],
                "result": result,
                "message": message,
                "timestamp": utc_now().isoformat(),
            }
        )

    def verify_token(
        self, actor: dict[str, Any], payload: GatePassVerifyRequest
    ) -> dict[str, Any]:
        """Single-use atomic Guard/Admin gate pass verification via SHA-256 token hash."""
        if actor["role"] not in {Role.GUARD.value, Role.ADMIN.value}:
            raise ForbiddenError("Only Security Guards or Administrators may verify gate passes")

        rate_limiter.check(f"gatepass:verify:{actor['id']}", max_requests=120, window_seconds=60)

        raw_token = payload.token.strip()
        preview = f"{raw_token[:10]}..." if len(raw_token) > 12 else raw_token
        now = utc_now()
        token_hash = hash_value(raw_token)

        token_doc = self.repos.qr_tokens.find_one(filters={"token_hash": token_hash})
        if token_doc is None:
            # Check if caller scanned/entered a gate_pass_id directly for an unapproved/rejected pass
            pass_by_id = self.repos.gate_passes.get_by_id(raw_token)
            if pass_by_id is not None and pass_by_id.get("status") in {"Pending", "Rejected"}:
                log = self._log_scan(
                    actor,
                    preview,
                    "NOT_APPROVED",
                    f"Gate pass status is {pass_by_id.get('status')}, not Approved.",
                    pass_doc=pass_by_id,
                )
                return {
                    "result": "NOT_APPROVED",
                    "valid": False,
                    "message": f"Gate pass is not approved (status: {pass_by_id.get('status')}).",
                    "gate_pass": self._serialize_pass(pass_by_id, reveal_raw_token=False),
                    "log_id": log["id"],
                    "timestamp": now.isoformat(),
                }
            if pass_by_id is not None and pass_by_id.get("status") == "Revoked":
                log = self._log_scan(
                    actor,
                    preview,
                    "REVOKED",
                    "Gate pass has been revoked by hostel authority.",
                    pass_doc=pass_by_id,
                )
                return {
                    "result": "REVOKED",
                    "valid": False,
                    "message": "This gate pass has been revoked.",
                    "gate_pass": self._serialize_pass(pass_by_id, reveal_raw_token=False),
                    "log_id": log["id"],
                    "timestamp": now.isoformat(),
                }

            log = self._log_scan(actor, preview, "INVALID", "Token not recognized")
            return {
                "result": "INVALID",
                "valid": False,
                "message": "Invalid gate pass token.",
                "gate_pass": None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        pass_doc = self.repos.gate_passes.get_by_id(token_doc["gate_pass_id"])

        if token_doc.get("status") == "Revoked" or (pass_doc and pass_doc.get("status") == "Revoked"):
            log = self._log_scan(
                actor,
                preview,
                "REVOKED",
                "Token revoked by hostel authority",
                pass_doc=pass_doc,
                token_doc=token_doc,
            )
            return {
                "result": "REVOKED",
                "valid": False,
                "message": "This gate pass QR token has been revoked.",
                "gate_pass": self._serialize_pass(pass_doc, reveal_raw_token=False) if pass_doc else None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        if token_doc.get("status") == "Used":
            log = self._log_scan(
                actor,
                preview,
                "USED",
                "Token already redeemed",
                pass_doc=pass_doc,
                token_doc=token_doc,
            )
            return {
                "result": "USED",
                "valid": False,
                "message": "This gate pass QR token has already been used.",
                "gate_pass": self._serialize_pass(pass_doc, reveal_raw_token=False) if pass_doc else None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        if pass_doc is None or pass_doc.get("status") != "Approved":
            status_txt = pass_doc.get("status") if pass_doc else "Missing"
            log = self._log_scan(
                actor,
                preview,
                "NOT_APPROVED",
                f"Parent gate pass is not approved ({status_txt})",
                pass_doc=pass_doc,
                token_doc=token_doc,
            )
            return {
                "result": "NOT_APPROVED",
                "valid": False,
                "message": f"Gate pass is not in Approved state ({status_txt}).",
                "gate_pass": self._serialize_pass(pass_doc, reveal_raw_token=False) if pass_doc else None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        expired = token_doc.get("status") == "Expired"
        if not expired:
            try:
                expired = now > datetime.fromisoformat(token_doc["expires_at"])
            except ValueError:
                expired = True

        if expired:
            self.repos.qr_tokens.update_by_id(token_doc["id"], {"status": "Expired"})
            if pass_doc.get("status") == "Approved":
                self.repos.gate_passes.update_by_id(
                    pass_doc["id"], {"status": "Expired", "updated_at": now.isoformat()}
                )
                pass_doc = self.repos.gate_passes.get_by_id(pass_doc["id"])
            log = self._log_scan(
                actor,
                preview,
                "EXPIRED",
                "Token validity window expired",
                pass_doc=pass_doc,
                token_doc=token_doc,
            )
            return {
                "result": "EXPIRED",
                "valid": False,
                "message": "This gate pass token has expired.",
                "gate_pass": self._serialize_pass(pass_doc, reveal_raw_token=False) if pass_doc else None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        # Atomic single-use redemption: concurrent scans cannot both win
        claimed_token = self.repos.qr_tokens.find_one_and_update_atomic(
            {"id": token_doc["id"], "status": "Active"},
            {
                "status": "Used",
                "used_at": now.isoformat(),
                "verified_by": actor["id"],
            },
        )
        if claimed_token is None:
            log = self._log_scan(
                actor,
                preview,
                "USED",
                "Token already redeemed",
                pass_doc=pass_doc,
                token_doc=token_doc,
            )
            return {
                "result": "USED",
                "valid": False,
                "message": "This gate pass QR token has already been used.",
                "gate_pass": self._serialize_pass(pass_doc, reveal_raw_token=False) if pass_doc else None,
                "log_id": log["id"],
                "timestamp": now.isoformat(),
            }

        updated_pass = self.repos.gate_passes.update_by_id(
            token_doc["gate_pass_id"],
            {"status": "Used", "updated_at": now.isoformat()},
        )
        log = self._log_scan(
            actor,
            preview,
            "VALID",
            "Exit verified and pass marked as used",
            pass_doc=updated_pass,
            token_doc=claimed_token,
        )
        record_activity(
            self.repos,
            token_doc["student_id"],
            action="GATE_EXIT_VERIFIED",
            module="gatepasses",
            summary="Gate pass verified at main gate",
            target_id=token_doc["gate_pass_id"],
        )
        return {
            "result": "VALID",
            "valid": True,
            "message": "Gate pass verified successfully.",
            "gate_pass": self._serialize_pass(updated_pass, reveal_raw_token=False) if updated_pass else None,
            "log_id": log["id"],
            "timestamp": now.isoformat(),
        }

    def list_guard_logs(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        """List gate scan logs for Guards, Admins, or hostel Wardens."""
        role = actor["role"]
        if role not in {
            Role.GUARD.value,
            Role.ADMIN.value,
            Role.WARDEN.value,
            Role.HOSTEL_FACULTY.value,
        }:
            raise ForbiddenError("Insufficient permissions to view guard verification logs")

        if role in {r.value for r in HOSTEL_SCOPE_ROLES}:
            hostel = actor.get("hostel")
            return self.repos.guard_logs.find_many(
                predicate=lambda l: l.get("hostel") == hostel,
                sort_key="timestamp",
                reverse=True,
            )
        return self.repos.guard_logs.find_many(sort_key="timestamp", reverse=True)
