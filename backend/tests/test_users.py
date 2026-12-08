"""Role provisioning, 8-role RBAC enforcement, and profile tamper prevention tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import (
    auth_headers,
    bootstrap_admin,
    create_staff_user,
    register_student,
)


def test_admin_can_provision_all_eight_roles_and_student_cannot(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    admin_tok = admin["access_token"]

    for idx, role in enumerate(
        ["WARDEN", "HOSTEL_FACULTY", "TEACHER", "LAB_ASSISTANT", "STAFF", "GUARD"]
    ):
        hostel = "H1" if role in {"WARDEN", "HOSTEL_FACULTY"} else None
        created = create_staff_user(
            client,
            admin_tok,
            role=role,
            email=f"{role.lower()}_{idx}@vidyapravah.test",
            hostel=hostel,
        )
        assert created["user"]["role"] == role

    student = register_student(client, email="stu@vidyapravah.test", roll_number="24CS201")
    forbidden = client.post(
        "/api/v1/users/",
        headers=auth_headers(student["access_token"]),
        json={
            "name": "Fake Warden",
            "email": "fakew@vidyapravah.test",
            "password": "Password123",
            "role": "WARDEN",
            "hostel": "H1",
        },
    )
    assert forbidden.status_code == 403


def test_self_update_blocks_mass_assignment_and_warden_hostel_isolation(
    client: TestClient,
) -> None:
    admin = bootstrap_admin(client)
    stu_h1 = register_student(
        client, email="h1@vidyapravah.test", roll_number="24CS202", hostel="H1"
    )
    register_student(
        client, email="h2@vidyapravah.test", roll_number="24CS203", hostel="H2"
    )
    warden_h1 = create_staff_user(
        client,
        admin["access_token"],
        role="WARDEN",
        email="wardenh1@vidyapravah.test",
        hostel="H1",
    )

    # Attempt role tamper on /users/me
    tamper = client.patch(
        "/api/v1/users/me",
        headers=auth_headers(stu_h1["access_token"]),
        json={"role": "ADMIN"},
    )
    assert tamper.status_code == 422

    # Valid safe profile update
    safe = client.patch(
        "/api/v1/users/me",
        headers=auth_headers(stu_h1["access_token"]),
        json={"phone": "+919999999999", "cgpa": 8.4},
    )
    assert safe.status_code == 200
    assert safe.json()["cgpa"] == 8.4

    # H1 Warden sees only H1 users
    h1_list = client.get("/api/v1/users/", headers=auth_headers(warden_h1["access_token"]))
    assert h1_list.status_code == 200
    emails = {u["email"] for u in h1_list.json()}
    assert "h1@vidyapravah.test" in emails
    assert "h2@vidyapravah.test" not in emails
