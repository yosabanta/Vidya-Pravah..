"""Help-a-Friend mock OTP generation, max-attempt lockout, and verification tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, register_student


def test_help_a_friend_otp_verification_and_lockout(client: TestClient) -> None:
    stu_a = register_student(
        client, email="helpa@vidyapravah.test", roll_number="24CS801"
    )
    stu_b = register_student(
        client, email="helpb@vidyapravah.test", roll_number="24CS802"
    )

    created = client.post(
        "/api/v1/help-a-friend/",
        headers=auth_headers(stu_a["access_token"]),
        json={
            "friend_name": "Karan",
            "friend_identifier": "24CS899",
            "help_type": "Parcel",
            "details": "Collect Amazon textbook parcel from main gate security.",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert "otp_hash" not in body
    otp_code = body["mock_otp_preview"]
    assert len(otp_code) == 6
    req_id = body["id"]

    # Other student cannot verify someone else's help request
    assert (
        client.post(
            f"/api/v1/help-a-friend/{req_id}/verify",
            headers=auth_headers(stu_b["access_token"]),
            json={"otp": otp_code},
        ).status_code
        == 403
    )

    # Wrong OTP fails (1st attempt)
    wrong_otp = "000000" if otp_code != "000000" else "999999"
    bad = client.post(
        f"/api/v1/help-a-friend/{req_id}/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"otp": wrong_otp},
    )
    assert bad.status_code == 400

    # Correct OTP succeeds
    good = client.post(
        f"/api/v1/help-a-friend/{req_id}/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"otp": otp_code},
    )
    assert good.status_code == 200
    assert good.json()["status"] == "Verified"

    # Re-verifying already verified request blocked
    again = client.post(
        f"/api/v1/help-a-friend/{req_id}/verify",
        headers=auth_headers(stu_a["access_token"]),
        json={"otp": otp_code},
    )
    assert again.status_code == 409


def test_help_a_friend_max_attempts_lockout(client: TestClient) -> None:
    stu = register_student(
        client, email="lock@vidyapravah.test", roll_number="24CS803"
    )
    created = client.post(
        "/api/v1/help-a-friend/",
        headers=auth_headers(stu["access_token"]),
        json={
            "friend_name": "Neha",
            "friend_identifier": "24CS888",
            "help_type": "Books",
            "details": "Library return desk",
        },
    ).json()
    req_id = created["id"]
    wrong_otp = "111111" if created["mock_otp_preview"] != "111111" else "222222"

    for _ in range(3):
        resp = client.post(
            f"/api/v1/help-a-friend/{req_id}/verify",
            headers=auth_headers(stu["access_token"]),
            json={"otp": wrong_otp},
        )
        assert resp.status_code == 400

    # 4th attempt should report request Failed / locked
    locked = client.post(
        f"/api/v1/help-a-friend/{req_id}/verify",
        headers=auth_headers(stu["access_token"]),
        json={"otp": created["mock_otp_preview"]},
    )
    assert locked.status_code == 409
