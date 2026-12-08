"""Hostel H1/H2 gate pass Segno QR, hashed storage, revocation, expiration, and atomic single-use tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.repositories import get_repositories
from tests.conftest import (
    auth_headers,
    bootstrap_admin,
    create_staff_user,
    register_student,
)


def test_gatepass_hostel_isolation_segno_qr_and_single_use_verification(
    client: TestClient,
) -> None:
    admin = bootstrap_admin(client)
    stu_h1 = register_student(
        client, email="gp_h1@vidyapravah.test", roll_number="24CS401", hostel="H1"
    )
    warden_h1 = create_staff_user(
        client, admin["access_token"], role="WARDEN", email="w1@vidyapravah.test", hostel="H1"
    )
    warden_h2 = create_staff_user(
        client, admin["access_token"], role="WARDEN", email="w2@vidyapravah.test", hostel="H2"
    )
    guard = create_staff_user(
        client, admin["access_token"], role="GUARD", email="guard@vidyapravah.test"
    )

    created = client.post(
        "/api/v1/gatepasses/",
        headers=auth_headers(stu_h1["access_token"]),
        json={
            "reason": "Medical appointment at city clinic",
            "destination": "City Hospital",
            "pass_type": "Medical",
            "departure_time": "2026-12-10T10:00:00",
            "expected_return_time": "2026-12-10T16:00:00",
        },
    )
    assert created.status_code == 201, created.text
    gp_id = created.json()["id"]
    assert created.json()["hostel"] == "H1"
    assert created.json()["qr_token"] is None

    # Unapproved pass cannot generate QR or verify at gate
    assert (
        client.get(
            f"/api/v1/gatepasses/{gp_id}/qr", headers=auth_headers(stu_h1["access_token"])
        ).status_code
        == 409
    )
    not_approved = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": gp_id},
    )
    assert not_approved.status_code == 200
    assert not_approved.json()["result"] == "NOT_APPROVED"
    assert not_approved.json()["valid"] is False

    # H2 Warden CANNOT view or approve H1 pass
    assert (
        client.get(
            f"/api/v1/gatepasses/{gp_id}", headers=auth_headers(warden_h2["access_token"])
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/gatepasses/{gp_id}/decide",
            headers=auth_headers(warden_h2["access_token"]),
            json={"decision": "Approved"},
        ).status_code
        == 403
    )

    # Guard & Student cannot decide gate pass or call verify without GUARD/ADMIN
    assert (
        client.post(
            f"/api/v1/gatepasses/{gp_id}/decide",
            headers=auth_headers(guard["access_token"]),
            json={"decision": "Approved"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/gatepasses/verify",
            headers=auth_headers(stu_h1["access_token"]),
            json={"token": "VP-GP-TEST"},
        ).status_code
        == 403
    )

    # H1 Warden approves H1 pass -> Segno QR & hashed token generated
    approved = client.post(
        f"/api/v1/gatepasses/{gp_id}/decide",
        headers=auth_headers(warden_h1["access_token"]),
        json={"decision": "Approved", "note": "Return before 18:00"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "Approved"
    qr_token = approved.json()["qr_token"]["token"]
    token_id = approved.json()["qr_token"]["id"]
    assert qr_token.startswith("VP-GP-")

    # Verify MongoDB stores token_hash & encrypted copy, NEVER raw plaintext token
    raw_db_tok = get_repositories().qr_tokens.get_by_id(token_id)
    assert raw_db_tok is not None
    assert "token" not in raw_db_tok
    assert raw_db_tok["token_hash"]
    assert raw_db_tok["token_ciphertext"]["alg"] == "AES-256-GCM"

    # Student retrieves Segno SVG QR (contains no PII/passwords/JWTs)
    qr_resp = client.get(
        f"/api/v1/gatepasses/{gp_id}/qr", headers=auth_headers(stu_h1["access_token"])
    )
    assert qr_resp.status_code == 200
    assert "<svg" in qr_resp.json()["qr_svg"]
    assert qr_resp.json()["qr_data_uri"].startswith("data:image/svg+xml")

    # Guard verifies valid QR -> VALID
    first_scan = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": qr_token},
    )
    assert first_scan.status_code == 200
    assert first_scan.json()["result"] == "VALID"
    assert first_scan.json()["valid"] is True

    # Guard scans same QR a second time -> USED (no replay!)
    second_scan = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": qr_token},
    )
    assert second_scan.status_code == 200
    assert second_scan.json()["result"] == "USED"
    assert second_scan.json()["valid"] is False

    # Unknown QR -> INVALID
    invalid_scan = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": "VP-GP-FORGED-TOKEN-999"},
    )
    assert invalid_scan.status_code == 200
    assert invalid_scan.json()["result"] == "INVALID"


def test_gatepass_expired_and_revoked_tokens(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    stu = register_student(
        client, email="gp_exp@vidyapravah.test", roll_number="24CS455", hostel="H1"
    )
    warden = create_staff_user(
        client, admin["access_token"], role="WARDEN", email="w_exp@vidyapravah.test", hostel="H1"
    )
    guard = create_staff_user(
        client, admin["access_token"], role="GUARD", email="g_exp@vidyapravah.test"
    )

    # 1) Revoked token lifecycle
    gp1 = client.post(
        "/api/v1/gatepasses/",
        headers=auth_headers(stu["access_token"]),
        json={
            "reason": "Bookstore visit",
            "destination": "Market",
            "departure_time": "2026-12-10T10:00:00",
            "expected_return_time": "2026-12-10T14:00:00",
        },
    ).json()["id"]
    tok1 = client.post(
        f"/api/v1/gatepasses/{gp1}/decide",
        headers=auth_headers(warden["access_token"]),
        json={"decision": "Approved"},
    ).json()["qr_token"]["token"]

    revoked = client.post(
        f"/api/v1/gatepasses/{gp1}/revoke",
        headers=auth_headers(warden["access_token"]),
        json={"reason": "Emergency hostel curfew"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "Revoked"

    scan_rev = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": tok1},
    )
    assert scan_rev.status_code == 200
    assert scan_rev.json()["result"] == "REVOKED"
    assert scan_rev.json()["valid"] is False

    # 2) Expired token lifecycle
    gp2 = client.post(
        "/api/v1/gatepasses/",
        headers=auth_headers(stu["access_token"]),
        json={
            "reason": "Bank errand",
            "destination": "City Bank",
            "departure_time": "2026-12-10T10:00:00",
            "expected_return_time": "2026-12-10T14:00:00",
        },
    ).json()["id"]
    app2 = client.post(
        f"/api/v1/gatepasses/{gp2}/decide",
        headers=auth_headers(warden["access_token"]),
        json={"decision": "Approved"},
    ).json()
    tok2 = app2["qr_token"]["token"]
    tok2_id = app2["qr_token"]["id"]

    past_iso = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    get_repositories().qr_tokens.update_by_id(tok2_id, {"expires_at": past_iso})

    scan_exp = client.post(
        "/api/v1/gatepasses/verify",
        headers=auth_headers(guard["access_token"]),
        json={"token": tok2},
    )
    assert scan_exp.status_code == 200
    assert scan_exp.json()["result"] == "EXPIRED"
    assert scan_exp.json()["valid"] is False


def test_gatepass_concurrent_single_use_redemption(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    stu_h1 = register_student(
        client, email="gp_conc@vidyapravah.test", roll_number="24CS499", hostel="H1"
    )
    warden_h1 = create_staff_user(
        client, admin["access_token"], role="WARDEN", email="wconc@vidyapravah.test", hostel="H1"
    )
    guard = create_staff_user(
        client, admin["access_token"], role="GUARD", email="gconc@vidyapravah.test"
    )

    gp_id = client.post(
        "/api/v1/gatepasses/",
        headers=auth_headers(stu_h1["access_token"]),
        json={
            "reason": "Weekend home visit",
            "destination": "Home",
            "pass_type": "Weekend",
            "departure_time": "2026-12-10T10:00:00",
            "expected_return_time": "2026-12-12T18:00:00",
        },
    ).json()["id"]

    qr_token = client.post(
        f"/api/v1/gatepasses/{gp_id}/decide",
        headers=auth_headers(warden_h1["access_token"]),
        json={"decision": "Approved"},
    ).json()["qr_token"]["token"]

    def attempt_scan() -> str:
        resp = client.post(
            "/api/v1/gatepasses/verify",
            headers=auth_headers(guard["access_token"]),
            json={"token": qr_token},
        )
        assert resp.status_code == 200
        return resp.json()["result"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: attempt_scan(), range(4)))

    assert results.count("VALID") == 1
    assert results.count("USED") == 3

    dash = client.get(
        "/api/v1/dashboards/summary", headers=auth_headers(guard["access_token"])
    )
    assert dash.status_code == 200
    assert dash.json()["metrics"]["valid_scans"] == 1
    assert dash.json()["metrics"]["rejected_scans"] == 3
