"""Biometric AES-256-GCM enrollment, server-issued blink liveness challenges, and face matching."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.config import get_settings
from app.core.biometrics import (
    compute_enrollment_centroid,
    cosine_similarity,
    decrypt_embedding,
    encrypt_embedding,
    euclidean_distance,
    evaluate_blink_ear_sequence,
    validate_embedding_vector,
)
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import Role
from app.core.rate_limit import rate_limiter
from app.core.security import generate_opaque_token, utc_now
from app.repositories import RepositoryRegistry
from app.schemas.attendance import (
    BiometricConsentRequest,
    BiometricEnrollRequest,
    BiometricVerifyRequest,
    LivenessVerifyRequest,
)
from app.services.activity_helper import record_activity

LIVENESS_LIMITATION_NOTICE = (
    "Blink detection using 68 facial landmarks is a lightweight anti-spoofing signal only. "
    "It does not defeat replayed videos, printed cut-outs, or tampered browser clients."
)


def _sanitize_enrollment_doc(student_id: str, doc: dict[str, Any] | None) -> dict[str, Any]:
    """Strip encrypted_embedding before returning biometric metadata in any API response."""
    if doc is None:
        return {
            "student_id": student_id,
            "consent_given": False,
            "consent_version": None,
            "consent_timestamp": None,
            "enrollment_status": "Not Enrolled",
            "sample_count": 0,
            "descriptor_version": None,
            "model_name": None,
            "updated_at": None,
            "deleted_at": None,
        }
    return {
        "student_id": doc["student_id"],
        "consent_given": bool(doc.get("consent_given", False)),
        "consent_version": doc.get("consent_version"),
        "consent_timestamp": doc.get("consent_timestamp"),
        "enrollment_status": doc.get("enrollment_status", "Not Enrolled"),
        "sample_count": int(doc.get("sample_count", 0)),
        "descriptor_version": doc.get("descriptor_version"),
        "model_name": doc.get("model_name"),
        "updated_at": doc.get("updated_at"),
        "deleted_at": doc.get("deleted_at"),
    }


class BiometricService:
    """Handles encrypted biometric templates, explicit consent, deletion, and liveness verification."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def get_status(self, actor: dict[str, Any]) -> dict[str, Any]:
        doc = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        return _sanitize_enrollment_doc(actor["id"], doc)

    def admin_list_statuses(self, admin_user: dict[str, Any]) -> list[dict[str, Any]]:
        if admin_user["role"] != Role.ADMIN.value:
            raise ForbiddenError("Only Administrators can inspect cohort biometric status")
        students = self.repos.users.find_many(filters={"role": Role.STUDENT.value}, sort_key="name")
        enrollments = {
            e["student_id"]: e for e in self.repos.biometric_enrollments.find_many()
        }
        out = []
        for stu in students:
            enr = enrollments.get(stu["id"])
            sanitized = _sanitize_enrollment_doc(stu["id"], enr)
            out.append(
                {
                    "student_id": stu["id"],
                    "student_name": stu["name"],
                    "roll_number": stu.get("roll_number"),
                    "consent_given": sanitized["consent_given"],
                    "consent_version": sanitized["consent_version"],
                    "enrollment_status": sanitized["enrollment_status"],
                    "updated_at": sanitized["updated_at"],
                }
            )
        return out

    def set_consent(
        self, actor: dict[str, Any], payload: BiometricConsentRequest
    ) -> dict[str, Any]:
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students manage personal biometric enrollment consent")

        settings = get_settings()
        now = utc_now().isoformat()
        existing = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})

        if payload.consent_given:
            has_template = existing is not None and bool(existing.get("encrypted_embedding"))
            new_status = "Enrolled" if has_template else "Consent Granted"
            data = {
                "student_id": actor["id"],
                "consent_given": True,
                "consent_version": payload.consent_version or settings.biometric_consent_version,
                "consent_timestamp": now,
                "enrollment_status": new_status,
                "descriptor_version": payload.descriptor_version,
                "model_name": payload.model_name,
                "updated_at": now,
            }
            if existing is None:
                data["sample_count"] = 0
                data["encrypted_embedding"] = None
                data["deleted_at"] = None
                doc = self.repos.biometric_enrollments.insert(data)
            else:
                doc = self.repos.biometric_enrollments.update_by_id(existing["id"], data)

            self.repos.users.update_by_id(
                actor["id"],
                {
                    "biometric_consent": True,
                    "biometric_enrolled": has_template,
                    "updated_at": now,
                },
            )
            record_activity(
                self.repos,
                actor["id"],
                action="BIOMETRIC_CONSENT_GRANTED",
                module="attendance",
                summary=f"Granted biometric consent ({data['consent_version']})",
            )
            return _sanitize_enrollment_doc(actor["id"], doc)

        # Consent withdrawal: stop verification immediately while preserving explicit revoked state
        if existing is None:
            doc = self.repos.biometric_enrollments.insert(
                {
                    "student_id": actor["id"],
                    "consent_given": False,
                    "consent_version": payload.consent_version or settings.biometric_consent_version,
                    "consent_timestamp": now,
                    "enrollment_status": "Consent Revoked",
                    "sample_count": 0,
                    "encrypted_embedding": None,
                    "updated_at": now,
                    "deleted_at": None,
                }
            )
        else:
            doc = self.repos.biometric_enrollments.update_by_id(
                existing["id"],
                {
                    "consent_given": False,
                    "enrollment_status": "Consent Revoked",
                    "updated_at": now,
                },
            )
        self.repos.users.update_by_id(
            actor["id"],
            {"biometric_consent": False, "biometric_enrolled": False, "updated_at": now},
        )
        record_activity(
            self.repos,
            actor["id"],
            action="BIOMETRIC_CONSENT_REVOKED",
            module="attendance",
            summary="Revoked biometric consent; face verification disabled",
        )
        return _sanitize_enrollment_doc(actor["id"], doc)

    def enroll(
        self,
        actor: dict[str, Any],
        payload: BiometricEnrollRequest,
        allow_reenroll: bool = False,
    ) -> dict[str, Any]:
        """Validate single-face multi-sample embeddings and store AES-256-GCM encrypted centroid."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may enroll personal biometric templates")

        existing = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        if existing is None or not existing.get("consent_given"):
            raise ForbiddenError(
                "Explicit biometric consent is required before capturing or storing face embeddings."
            )

        if (
            not allow_reenroll
            and existing.get("enrollment_status") == "Enrolled"
            and existing.get("encrypted_embedding")
        ):
            raise ConflictError(
                "An active biometric enrollment already exists. Use re-enrollment or delete existing data first."
            )

        centroid = compute_enrollment_centroid(payload.samples)
        encrypted_blob = encrypt_embedding(centroid, student_id=actor["id"])
        now = utc_now().isoformat()

        doc = self.repos.biometric_enrollments.update_by_id(
            existing["id"],
            {
                "enrollment_status": "Enrolled",
                "sample_count": len(payload.samples),
                "descriptor_version": payload.descriptor_version,
                "model_name": payload.model_name,
                "encrypted_embedding": encrypted_blob,
                "deleted_at": None,
                "updated_at": now,
            },
        )
        self.repos.users.update_by_id(
            actor["id"],
            {"biometric_consent": True, "biometric_enrolled": True, "updated_at": now},
        )
        record_activity(
            self.repos,
            actor["id"],
            action="BIOMETRIC_REENROLLED" if allow_reenroll else "BIOMETRIC_ENROLLED",
            module="attendance",
            summary=f"Encrypted face template stored ({len(payload.samples)} samples, AES-256-GCM)",
        )
        return _sanitize_enrollment_doc(actor["id"], doc)

    def delete_biometric_data(self, actor: dict[str, Any]) -> dict[str, Any]:
        """Permanently purge encrypted biometric embedding and revoke consent."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may erase their biometric template")

        now = utc_now().isoformat()
        existing = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        if existing is not None:
            self.repos.biometric_enrollments.delete_by_id(existing["id"])

        self.repos.users.update_by_id(
            actor["id"],
            {"biometric_consent": False, "biometric_enrolled": False, "updated_at": now},
        )
        record_activity(
            self.repos,
            actor["id"],
            action="DELETE_BIOMETRIC_TEMPLATE",
            module="attendance",
            summary="Deleted encrypted biometric template and withdrew consent",
        )
        res = _sanitize_enrollment_doc(actor["id"], None)
        res["enrollment_status"] = "Deleted"
        res["deleted_at"] = now
        return res

    def create_liveness_challenge(self, actor: dict[str, Any]) -> dict[str, Any]:
        """Issue a short-lived server-bound blink challenge ID."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may request biometric liveness challenges")

        rate_limiter.check(f"bio:challenge:{actor['id']}", max_requests=30, window_seconds=300)
        settings = get_settings()
        now = utc_now()
        expires_at = now + timedelta(seconds=settings.liveness_challenge_ttl_seconds)

        doc = self.repos.liveness_challenges.insert(
            {
                "id": f"liv_{generate_opaque_token(12)}",
                "student_id": actor["id"],
                "status": "Pending",
                "required_blinks": 1,
                "ear_threshold": 0.23,
                "created_at": now.isoformat(),
                "expires_at": expires_at.isoformat(),
                "expires_at_dt": expires_at + timedelta(minutes=5),
            }
        )
        return {
            "challenge_id": doc["id"],
            "required_blinks": doc["required_blinks"],
            "ear_threshold": doc["ear_threshold"],
            "expires_at": doc["expires_at"],
            "limitations_notice": LIVENESS_LIMITATION_NOTICE,
        }

    def verify_liveness_challenge(
        self, actor: dict[str, Any], payload: LivenessVerifyRequest
    ) -> dict[str, Any]:
        """Verify server-issued blink challenge via landmark EAR sequence and prevent replay."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may complete liveness challenges")

        rate_limiter.check(f"bio:liveness:{actor['id']}", max_requests=30, window_seconds=300)

        challenge = self.repos.liveness_challenges.get_by_id(payload.challenge_id)
        if challenge is None:
            raise NotFoundError("Liveness challenge not found or expired")
        if challenge.get("student_id") != actor["id"]:
            raise ForbiddenError("Cannot submit liveness for another student's challenge")
        if challenge.get("status") != "Pending":
            raise ConflictError("Liveness challenge has already been used or invalidated")

        now = utc_now()
        try:
            if now > datetime.fromisoformat(challenge["expires_at"]):
                self.repos.liveness_challenges.update_by_id(
                    challenge["id"], {"status": "Expired"}
                )
                raise AppError("Liveness challenge timed out. Request a new challenge.", status_code=400, code="LIVENESS_EXPIRED")
        except ValueError as exc:
            raise AppError("Invalid challenge expiration", status_code=400) from exc

        passed, msg = evaluate_blink_ear_sequence(
            payload.ear_samples, ear_threshold=float(challenge.get("ear_threshold", 0.23))
        )
        if not passed:
            self.repos.liveness_challenges.update_by_id(
                challenge["id"], {"status": "Failed", "failure_reason": msg}
            )
            raise AppError(msg, status_code=400, code="LIVENESS_INVALID")

        updated = self.repos.liveness_challenges.find_one_and_update_atomic(
            {"id": challenge["id"], "student_id": actor["id"], "status": "Pending"},
            {"status": "LivenessPassed", "liveness_passed_at": now.isoformat()},
        )
        if updated is None:
            raise ConflictError("Liveness challenge could not be claimed (already used).")

        return {
            "challenge_id": updated["id"],
            "liveness_passed": True,
            "message": msg,
            "expires_at": updated["expires_at"],
        }

    def verify_face(
        self, actor: dict[str, Any], payload: BiometricVerifyRequest
    ) -> dict[str, Any]:
        """Verify live face embedding against authenticated student's AES-256-GCM template."""
        if actor["role"] != Role.STUDENT.value:
            raise ForbiddenError("Only students may perform biometric face verification")

        settings = get_settings()
        # Enforce failure rate-limiting cleanly before running crypto work
        rate_limiter.check(f"bio:verify_calls:{actor['id']}", max_requests=25, window_seconds=300)

        enrollment = self.repos.biometric_enrollments.find_one(filters={"student_id": actor["id"]})
        if (
            enrollment is None
            or not enrollment.get("consent_given")
            or enrollment.get("enrollment_status") != "Enrolled"
            or not enrollment.get("encrypted_embedding")
        ):
            raise ForbiddenError(
                "No active biometric enrollment with valid consent exists for your account."
            )

        challenge = self.repos.liveness_challenges.find_one_and_update_atomic(
            {"id": payload.challenge_id, "student_id": actor["id"], "status": "LivenessPassed"},
            {"status": "Consumed", "consumed_at": utc_now().isoformat()},
        )
        if challenge is None:
            rate_limiter.check(f"bio:fail:{actor['id']}", max_requests=5, window_seconds=300)
            raise ForbiddenError(
                "Valid unconsumed blink liveness challenge for your account is required before face verification."
            )

        now = utc_now()
        try:
            if now > datetime.fromisoformat(challenge["expires_at"]):
                rate_limiter.check(f"bio:fail:{actor['id']}", max_requests=5, window_seconds=300)
                raise AppError("Liveness challenge expired before face verification.", status_code=400, code="LIVENESS_EXPIRED")
        except ValueError as exc:
            raise AppError("Invalid liveness expiry", status_code=400) from exc

        live_vec = validate_embedding_vector(payload.descriptor)
        enrolled_vec = decrypt_embedding(
            enrollment["encrypted_embedding"], student_id=actor["id"]
        )

        dist = round(euclidean_distance(enrolled_vec, live_vec), 4)
        cos = round(cosine_similarity(enrolled_vec, live_vec), 4)
        threshold = float(settings.biometric_distance_threshold)

        if dist > threshold:
            # Record failed attempt against strict failure budget
            rate_limiter.check(f"bio:fail:{actor['id']}", max_requests=5, window_seconds=300)
            record_activity(
                self.repos,
                actor["id"],
                action="BIOMETRIC_VERIFY_FAILED",
                module="attendance",
                summary=f"Face verification rejected (distance {dist:.4f} > {threshold:.2f})",
            )
            return {
                "verified": False,
                "distance": dist,
                "cosine_similarity": cos,
                "threshold": threshold,
                "message": (
                    f"Face did not match enrolled template (distance {dist:.3f} > {threshold:.2f}). "
                    "Use better lighting or ask your Teacher/Lab Assistant for authorized manual verification."
                ),
                "verification_receipt_id": None,
                "expires_at": None,
            }

        receipt_exp = now + timedelta(seconds=settings.biometric_receipt_ttl_seconds)
        receipt = self.repos.liveness_challenges.insert(
            {
                "id": f"vrf_{generate_opaque_token(12)}",
                "student_id": actor["id"],
                "status": "VerifiedReceipt",
                "distance": dist,
                "cosine_similarity": cos,
                "created_at": now.isoformat(),
                "expires_at": receipt_exp.isoformat(),
                "expires_at_dt": receipt_exp + timedelta(minutes=5),
            }
        )
        return {
            "verified": True,
            "distance": dist,
            "cosine_similarity": cos,
            "threshold": threshold,
            "message": "Face verification succeeded.",
            "verification_receipt_id": receipt["id"],
            "expires_at": receipt["expires_at"],
        }
