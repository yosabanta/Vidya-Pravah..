"""Help-a-Friend service with isolated MockOTPProvider (hashed storage, expiry, attempt limit)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import Role
from app.core.rate_limit import rate_limiter
from app.core.security import generate_numeric_otp, hash_value, utc_now, verify_hashed_value
from app.repositories import RepositoryRegistry
from app.schemas.help_request import HelpRequestCreateRequest, HelpRequestVerifyOtpRequest
from app.services.activity_helper import record_activity


class MockOTPProvider:
    """Simulated campus SMS/OTP verification provider isolated for Help-a-Friend."""

    def issue_otp(self) -> tuple[str, str, str]:
        """Return (raw_otp, sha256_otp_hash, expires_at_iso)."""
        settings = get_settings()
        otp = generate_numeric_otp(6)
        expires_at = utc_now() + timedelta(minutes=settings.help_otp_ttl_minutes)
        return otp, hash_value(otp), expires_at.isoformat()

    def verify_otp(self, candidate_otp: str, expected_hash: str) -> bool:
        """Constant-time verification against hashed OTP."""
        return verify_hashed_value(candidate_otp.strip(), expected_hash)


def _to_public_help_request(
    doc: dict[str, Any], mock_otp_preview: str | None = None
) -> dict[str, Any]:
    """Never expose otp_hash in API responses."""
    return {
        "id": doc["id"],
        "requester_id": doc["requester_id"],
        "requester_name": doc["requester_name"],
        "requester_roll": doc.get("requester_roll"),
        "friend_name": doc["friend_name"],
        "friend_identifier": doc["friend_identifier"],
        "help_type": doc["help_type"],
        "details": doc["details"],
        "status": doc["status"],
        "attempts": doc["attempts"],
        "max_attempts": doc["max_attempts"],
        "otp_expires_at": doc["otp_expires_at"],
        "verified_at": doc.get("verified_at"),
        "created_at": doc["created_at"],
        "mock_otp_preview": mock_otp_preview,
    }


class HelpService:
    """Manages student peer assistance requests and mock OTP verification."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos
        self.otp_provider = MockOTPProvider()

    def create_request(
        self, actor: dict[str, Any], payload: HelpRequestCreateRequest
    ) -> dict[str, Any]:
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students can create Help-a-Friend requests")

        rate_limiter.check(f"help:create:{actor['id']}", max_requests=15, window_seconds=300)
        settings = get_settings()
        raw_otp, otp_hash, expires_at = self.otp_provider.issue_otp()
        now = utc_now().isoformat()

        doc = self.repos.help_requests.insert(
            {
                "requester_id": actor["id"],
                "requester_name": actor["name"],
                "requester_roll": actor.get("roll_number"),
                "friend_name": payload.friend_name,
                "friend_identifier": payload.friend_identifier,
                "help_type": payload.help_type,
                "details": payload.details,
                "otp_hash": otp_hash,
                "otp_expires_at": expires_at,
                "attempts": 0,
                "max_attempts": settings.help_otp_max_attempts,
                "status": "Pending OTP",
                "verified_at": None,
                "created_at": now,
            }
        )
        record_activity(
            self.repos,
            actor["id"],
            action="CREATE_HELP_REQUEST",
            module="help-a-friend",
            summary=f"Created Help-a-Friend request for {doc['friend_name']}",
            target_id=doc["id"],
        )
        preview = (
            raw_otp if (settings.app_env == "development" and settings.expose_mock_otp) else None
        )
        return _to_public_help_request(doc, mock_otp_preview=preview)

    def list_requests(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        role = actor["role"]
        if role == Role.ADMIN.value:
            docs = self.repos.help_requests.find_many(sort_key="created_at", reverse=True)
        elif role == Role.STUDENT.value:
            docs = self.repos.help_requests.find_many(
                filters={"requester_id": actor["id"]}, sort_key="created_at", reverse=True
            )
        else:
            raise ForbiddenError("Access denied to Help-a-Friend requests")
        return [_to_public_help_request(d) for d in docs]

    def verify_otp(
        self, actor: dict[str, Any], request_id: str, payload: HelpRequestVerifyOtpRequest
    ) -> dict[str, Any]:
        doc = self.repos.help_requests.get_by_id(request_id)
        if doc is None:
            raise NotFoundError("Help request not found")
        if doc.get("requester_id") != actor["id"]:
            raise ForbiddenError("Only the requesting student may verify this OTP")

        rate_limiter.check(f"help:verify:{actor['id']}", max_requests=20, window_seconds=300)

        if doc.get("status") == "Verified":
            raise ConflictError("This Help-a-Friend request is already verified")
        if doc.get("status") in {"Failed", "Expired"}:
            raise ConflictError(f"Help request is no longer active ({doc.get('status')})")

        now = utc_now()
        try:
            if now > datetime.fromisoformat(doc["otp_expires_at"]):
                self.repos.help_requests.update_by_id(request_id, {"status": "Expired"})
                raise AppError("Mock OTP has expired", status_code=400, code="OTP_EXPIRED")
        except ValueError as exc:
            raise AppError("Invalid OTP expiry state", status_code=400) from exc

        attempts = int(doc.get("attempts", 0))
        max_attempts = int(doc.get("max_attempts", 3))
        if attempts >= max_attempts:
            self.repos.help_requests.update_by_id(request_id, {"status": "Failed"})
            raise AppError("Maximum OTP attempts exceeded", status_code=400, code="OTP_LOCKED")

        if not self.otp_provider.verify_otp(payload.otp, doc["otp_hash"]):
            new_attempts = attempts + 1
            new_status = "Failed" if new_attempts >= max_attempts else "Pending OTP"
            self.repos.help_requests.update_by_id(
                request_id, {"attempts": new_attempts, "status": new_status}
            )
            remaining = max(0, max_attempts - new_attempts)
            raise AppError(
                f"Invalid OTP code. {remaining} attempt(s) remaining.",
                status_code=400,
                code="OTP_INVALID",
            )

        updated = self.repos.help_requests.update_by_id(
            request_id,
            {
                "status": "Verified",
                "verified_at": now.isoformat(),
                "attempts": attempts + 1,
            },
        )
        record_activity(
            self.repos,
            actor["id"],
            action="VERIFY_HELP_OTP",
            module="help-a-friend",
            summary=f"Verified peer help OTP for {doc['friend_name']}",
            target_id=request_id,
        )
        return _to_public_help_request(updated)
