"""Attendance Segno QR, rotation/expiration, AES-256-GCM biometrics, blink liveness, and fallback tests."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.rate_limit import rate_limiter
from app.repositories import get_repositories
from tests.conftest import (
    auth_headers,
    bootstrap_admin,
    create_staff_user,
    register_student,
)


def _sample_embedding(seed: float = 0.25, noise: float = 0.0) -> list[float]:
    """Generate a deterministic valid 128-d face embedding vector for isolated tests."""
    return [round(math.sin(seed * (i + 1)) * 0.22 + noise, 5) for i in range(128)]


def _valid_blink_ear_sequence() -> list[float]:
    """Open eyes -> blink closure (<= 0.23) -> eyes reopened (> 0.23)."""
    return [0.31, 0.30, 0.28, 0.17, 0.15, 0.27, 0.30]


def test_biometric_key_must_not_match_jwt_secret() -> None:
    s = Settings(
        APP_ENV="production",
        JWT_SECRET="same-secret-value-not-allowed-32",
        BIOMETRIC_ENCRYPTION_KEY="same-secret-value-not-allowed-32",
    )
    with pytest.raises(ValueError, match="never equal JWT_SECRET"):
        s.resolve_biometric_key_bytes()


def test_attendance_segno_qr_lab_assistant_assignment_and_fallback(
    client: TestClient,
) -> None:
    admin = bootstrap_admin(client)
    teacher = create_staff_user(
        client, admin["access_token"], role="TEACHER", email="prof@vidyapravah.test"
    )
    assigned_la = create_staff_user(
        client, admin["access_token"], role="LAB_ASSISTANT", email="la1@vidyapravah.test"
    )
    unassigned_la = create_staff_user(
        client, admin["access_token"], role="LAB_ASSISTANT", email="la2@vidyapravah.test"
    )
    stu = register_student(
        client, email="att_stu@vidyapravah.test", roll_number="24CS601"
    )

    sess = client.post(
        "/api/v1/attendance/sessions",
        headers=auth_headers(teacher["access_token"]),
        json={
            "subject": "Distributed Systems Lab",
            "course_code": "CS601L",
            "department": "CSE",
            "semester": "6",
            "room": "Lab-2",
            "token_ttl_seconds": 30,
            "assigned_to": assigned_la["user"]["id"],
            "attendance_mode": "BIOMETRIC_AND_QR",
            "allow_qr_fallback": True,
        },
    )
    assert sess.status_code == 201, sess.text
    sess_id = sess.json()["id"]
    first_tok = sess.json()["active_token"]["token"]

    # Student session listing never leaks active_token directly
    stu_sessions = client.get(
        "/api/v1/attendance/sessions", headers=auth_headers(stu["access_token"])
    )
    assert stu_sessions.status_code == 200
    assert stu_sessions.json()[0]["active_token"] is None

    # Assigned Lab Assistant can render Segno QR; unassigned Lab Assistant & Student are blocked
    la_qr = client.get(
        f"/api/v1/attendance/sessions/{sess_id}/qr",
        headers=auth_headers(assigned_la["access_token"]),
    )
    assert la_qr.status_code == 200
    assert "<svg" in la_qr.json()["qr_svg"]

    assert (
        client.get(
            f"/api/v1/attendance/sessions/{sess_id}/qr",
            headers=auth_headers(unassigned_la["access_token"]),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/attendance/sessions/{sess_id}/qr",
            headers=auth_headers(stu["access_token"]),
        ).status_code
        == 403
    )

    # Rotate token invalidates previous token
    rotated = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/rotate-token",
        headers=auth_headers(assigned_la["access_token"]),
    )
    assert rotated.status_code == 200
    second_tok = rotated.json()["active_token"]["token"]
    assert second_tok != first_tok

    assert (
        client.post(
            "/api/v1/attendance/check-in",
            headers=auth_headers(stu["access_token"]),
            json={"token": first_tok},
        ).status_code
        == 400
    )

    # Non-enrolled student uses permitted QR fallback (without penalized biometric requirement)
    ok = client.post(
        "/api/v1/attendance/check-in",
        headers=auth_headers(stu["access_token"]),
        json={"token": second_tok},
    )
    assert ok.status_code == 201
    assert ok.json()["status"] == "Present"
    assert ok.json()["verification_method"] == "QR_FALLBACK"

    # Duplicate check-in prevented (409)
    assert (
        client.post(
            "/api/v1/attendance/check-in",
            headers=auth_headers(stu["access_token"]),
            json={"token": second_tok},
        ).status_code
        == 409
    )

    # Export CSV includes verification method and student row
    csv_resp = client.get(
        f"/api/v1/attendance/sessions/{sess_id}/export.csv",
        headers=auth_headers(teacher["access_token"]),
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "24CS601" in csv_resp.text
    assert "QR_FALLBACK" in csv_resp.text


def test_full_biometric_enrollment_encryption_liveness_and_attendance_flow(
    client: TestClient,
) -> None:
    admin = bootstrap_admin(client)
    teacher = create_staff_user(
        client, admin["access_token"], role="TEACHER", email="bio_t@vidyapravah.test"
    )
    stu_a = register_student(
        client, email="bio_a@vidyapravah.test", roll_number="24CS610"
    )
    stu_b = register_student(
        client, email="bio_b@vidyapravah.test", roll_number="24CS611"
    )

    base_vec_a = _sample_embedding(0.25)

    # 1) Cannot enroll without consent
    assert (
        client.post(
            "/api/v1/attendance/biometric/enroll",
            headers=auth_headers(stu_a["access_token"]),
            json={"samples": [base_vec_a, base_vec_a, base_vec_a]},
        ).status_code
        == 403
    )

    # Grant explicit consent
    con = client.post(
        "/api/v1/attendance/biometric/consent",
        headers=auth_headers(stu_a["access_token"]),
        json={"consent_given": True, "consent_version": "v1.0"},
    )
    assert con.status_code == 200
    assert con.json()["consent_given"] is True

    # 2) Divergent multi-person samples rejected during enrollment
    other_vec = _sample_embedding(1.9)
    assert (
        client.post(
            "/api/v1/attendance/biometric/enroll",
            headers=auth_headers(stu_a["access_token"]),
            json={"samples": [base_vec_a, base_vec_a, other_vec]},
        ).status_code
        == 400
    )

    # 3) Valid 3-sample enrollment succeeds & stores AES-256-GCM encrypted embedding
    enrolled = client.post(
        "/api/v1/attendance/biometric/enroll",
        headers=auth_headers(stu_a["access_token"]),
        json={
            "samples": [
                _sample_embedding(0.25, 0.0),
                _sample_embedding(0.25, 0.005),
                _sample_embedding(0.25, -0.004),
            ]
        },
    )
    assert enrolled.status_code == 200, enrolled.text
    assert enrolled.json()["enrollment_status"] == "Enrolled"
    assert "encrypted_embedding" not in enrolled.json()

    # Duplicate active enrollment rejected unless using /re-enroll
    assert (
        client.post(
            "/api/v1/attendance/biometric/enroll",
            headers=auth_headers(stu_a["access_token"]),
            json={"samples": [base_vec_a, base_vec_a, base_vec_a]},
        ).status_code
        == 409
    )

    # Confirm encrypted blob stored in MongoDB and never exposed via user profile / admin overview
    db_doc = get_repositories().biometric_enrollments.find_one(
        filters={"student_id": stu_a["user"]["id"]}
    )
    assert db_doc is not None
    assert db_doc["encrypted_embedding"]["alg"] == "AES-256-GCM"
    assert "ciphertext_b64" in db_doc["encrypted_embedding"]
    me_res = client.get("/api/v1/auth/me", headers=auth_headers(stu_a["access_token"]))
    assert "encrypted_embedding" not in me_res.json()
    admin_ov = client.get(
        "/api/v1/attendance/biometric/admin-overview",
        headers=auth_headers(admin["access_token"]),
    )
    assert admin_ov.status_code == 200
    assert "encrypted_embedding" not in str(admin_ov.json())

    # 4) Server-issued liveness challenge & blink EAR validation
    sess = client.post(
        "/api/v1/attendance/sessions",
        headers=auth_headers(teacher["access_token"]),
        json={
            "subject": "AI Security",
            "course_code": "CS620",
            "attendance_mode": "BIOMETRIC_AND_QR",
            "allow_qr_fallback": True,
        },
    ).json()
    sess_id = sess["id"]
    sess_token = sess["active_token"]["token"]

    # Enrolled student CANNOT bypass biometric check-in via plain QR
    assert (
        client.post(
            "/api/v1/attendance/check-in",
            headers=auth_headers(stu_a["access_token"]),
            json={"token": sess_token},
        ).status_code
        == 403
    )

    # Reject flat/fake EAR sequence (no blink)
    bad_ch = client.post(
        "/api/v1/attendance/liveness/challenge",
        headers=auth_headers(stu_a["access_token"]),
    ).json()["challenge_id"]
    assert (
        client.post(
            "/api/v1/attendance/liveness/verify",
            headers=auth_headers(stu_a["access_token"]),
            json={"challenge_id": bad_ch, "ear_samples": [0.30, 0.30, 0.30, 0.30]},
        ).status_code
        == 400
    )

    # Reject expired liveness challenge
    exp_ch = client.post(
        "/api/v1/attendance/liveness/challenge",
        headers=auth_headers(stu_a["access_token"]),
    ).json()["challenge_id"]
    get_repositories().liveness_challenges.update_by_id(
        exp_ch,
        {"expires_at": (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()},
    )
    assert (
        client.post(
            "/api/v1/attendance/liveness/verify",
            headers=auth_headers(stu_a["access_token"]),
            json={"challenge_id": exp_ch, "ear_samples": _valid_blink_ear_sequence()},
        ).status_code
        == 400
    )

    # Cross-student challenge submission rejected (Student B cannot verify Student A's challenge)
    ch_a = client.post(
        "/api/v1/attendance/liveness/challenge",
        headers=auth_headers(stu_a["access_token"]),
    ).json()["challenge_id"]
    assert (
        client.post(
            "/api/v1/attendance/liveness/verify",
            headers=auth_headers(stu_b["access_token"]),
            json={"challenge_id": ch_a, "ear_samples": _valid_blink_ear_sequence()},
        ).status_code
        == 403
    )

    # Valid blink sequence passes
    liv_ok = client.post(
        "/api/v1/attendance/liveness/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"challenge_id": ch_a, "ear_samples": _valid_blink_ear_sequence()},
    )
    assert liv_ok.status_code == 200
    assert liv_ok.json()["liveness_passed"] is True

    # Mismatched face fails verification cleanly without marking attendance
    v_fail = client.post(
        "/api/v1/attendance/biometric/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"challenge_id": ch_a, "descriptor": other_vec},
    )
    assert v_fail.status_code == 200
    assert v_fail.json()["verified"] is False
    assert v_fail.json()["verification_receipt_id"] is None

    # Replaying consumed challenge ch_a rejected (403)
    assert (
        client.post(
            "/api/v1/attendance/biometric/verify",
            headers=auth_headers(stu_a["access_token"]),
            json={"challenge_id": ch_a, "descriptor": base_vec_a},
        ).status_code
        == 403
    )

    # Fresh challenge -> matching descriptor -> verification receipt -> attendance recorded!
    ch2 = client.post(
        "/api/v1/attendance/liveness/challenge",
        headers=auth_headers(stu_a["access_token"]),
    ).json()["challenge_id"]
    client.post(
        "/api/v1/attendance/liveness/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"challenge_id": ch2, "ear_samples": _valid_blink_ear_sequence()},
    )
    v_ok = client.post(
        "/api/v1/attendance/biometric/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"challenge_id": ch2, "descriptor": _sample_embedding(0.25, 0.002)},
    )
    assert v_ok.status_code == 200
    assert v_ok.json()["verified"] is True
    receipt_id = v_ok.json()["verification_receipt_id"]

    # Check-in with forged/cross-student attempt fails; check-in with Stu A receipt succeeds
    assert (
        client.post(
            "/api/v1/attendance/check-in",
            headers=auth_headers(stu_b["access_token"]),
            json={"token": sess_token, "verification_receipt_id": receipt_id},
        ).status_code
        == 403
    )
    marked = client.post(
        "/api/v1/attendance/check-in",
        headers=auth_headers(stu_a["access_token"]),
        json={"token": sess_token, "verification_receipt_id": receipt_id},
    )
    assert marked.status_code == 201
    assert marked.json()["verification_method"] == "BIOMETRIC_LIVENESS_QR"
    assert marked.json()["biometric_verified"] is True
    assert marked.json()["liveness_passed"] is True

    # Teacher manually verifies Stu B as classroom fallback
    manual_b = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/manual-mark",
        headers=auth_headers(teacher["access_token"]),
        json={"student_id": stu_b["user"]["id"], "note": "Student camera blocked"},
    )
    assert manual_b.status_code == 201
    assert manual_b.json()["verification_method"] == "MANUAL_VERIFIED"


def test_biometric_rate_limit_revocation_and_deletion(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    stu = register_student(
        client, email="dpdp@vidyapravah.test", roll_number="24CS602"
    )
    vec = _sample_embedding(0.45)
    other = _sample_embedding(2.1)

    client.post(
        "/api/v1/attendance/biometric/consent",
        headers=auth_headers(stu["access_token"]),
        json={"consent_given": True},
    )
    client.post(
        "/api/v1/attendance/biometric/enroll",
        headers=auth_headers(stu["access_token"]),
        json={"samples": [vec, vec, vec]},
    )

    # Enable rate limiter for failed biometric verification flood check
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    from app.config import get_settings

    get_settings.cache_clear()
    rate_limiter.clear()
    try:
        for idx in range(6):
            ch = client.post(
                "/api/v1/attendance/liveness/challenge",
                headers=auth_headers(stu["access_token"]),
            ).json()["challenge_id"]
            client.post(
                "/api/v1/attendance/liveness/verify",
                headers=auth_headers(stu["access_token"]),
                json={"challenge_id": ch, "ear_samples": _valid_blink_ear_sequence()},
            )
            resp = client.post(
                "/api/v1/attendance/biometric/verify",
                headers=auth_headers(stu["access_token"]),
                json={"challenge_id": ch, "descriptor": other},
            )
            if idx < 5:
                assert resp.status_code == 200
                assert resp.json()["verified"] is False
            else:
                assert resp.status_code == 429
    finally:
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
        get_settings.cache_clear()
        rate_limiter.clear()

    # Revoke consent -> status updated, face verification blocked
    revoked = client.post(
        "/api/v1/attendance/biometric/consent",
        headers=auth_headers(stu["access_token"]),
        json={"consent_given": False},
    )
    assert revoked.status_code == 200
    assert revoked.json()["consent_given"] is False
    assert revoked.json()["enrollment_status"] == "Consent Revoked"

    # Re-grant consent & re-enroll -> Delete permanently
    client.post(
        "/api/v1/attendance/biometric/consent",
        headers=auth_headers(stu["access_token"]),
        json={"consent_given": True},
    )
    reenroll = client.post(
        "/api/v1/attendance/biometric/re-enroll",
        headers=auth_headers(stu["access_token"]),
        json={"samples": [vec, vec, vec]},
    )
    assert reenroll.status_code == 200
    assert reenroll.json()["enrollment_status"] == "Enrolled"

    deleted = client.delete(
        "/api/v1/attendance/biometric", headers=auth_headers(stu["access_token"])
    )
    assert deleted.status_code == 200
    assert deleted.json()["consent_given"] is False
    assert deleted.json()["enrollment_status"] == "Deleted"
    assert (
        get_repositories().biometric_enrollments.find_one(
            filters={"student_id": stu["user"]["id"]}
        )
        is None
    )
