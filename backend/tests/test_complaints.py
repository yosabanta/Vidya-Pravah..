"""Complaint lifecycle, object-level ownership, hostel scoping, SLA, and reopen tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import (
    auth_headers,
    bootstrap_admin,
    create_staff_user,
    register_student,
)


def test_complaint_full_lifecycle_and_object_isolation(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    stu_a = register_student(
        client, email="stua@vidyapravah.test", roll_number="24CS301", hostel="H1"
    )
    stu_b = register_student(
        client, email="stub@vidyapravah.test", roll_number="24CS302", hostel="H2"
    )
    staff = create_staff_user(
        client, admin["access_token"], role="STAFF", email="staff@vidyapravah.test"
    )
    warden_h2 = create_staff_user(
        client,
        admin["access_token"],
        role="WARDEN",
        email="wardenh2@vidyapravah.test",
        hostel="H2",
    )

    # Student A files H1 complaint
    created = client.post(
        "/api/v1/complaints/",
        headers=auth_headers(stu_a["access_token"]),
        json={
            "title": "Water cooler leak on 2nd floor",
            "description": "Corridor water dispenser leaking continuously.",
            "category": "Maintenance",
            "priority": "High",
            "scope": "Hostel",
            "hostel": "H1",
        },
    )
    assert created.status_code == 201, created.text
    cmp_id = created.json()["id"]
    assert created.json()["status"] == "Pending"

    # Student B cannot view Student A's complaint
    assert (
        client.get(
            f"/api/v1/complaints/{cmp_id}", headers=auth_headers(stu_b["access_token"])
        ).status_code
        == 403
    )

    # H2 Warden cannot assign H1 complaint
    assert (
        client.post(
            f"/api/v1/complaints/{cmp_id}/assign",
            headers=auth_headers(warden_h2["access_token"]),
            json={"assigned_to": staff["user"]["id"]},
        ).status_code
        == 403
    )

    # Admin assigns to Staff
    assigned = client.post(
        f"/api/v1/complaints/{cmp_id}/assign",
        headers=auth_headers(admin["access_token"]),
        json={"assigned_to": staff["user"]["id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "Assigned"
    assert assigned.json()["assigned_to"] == staff["user"]["id"]

    # Assigned Staff resolves complaint
    resolved = client.patch(
        f"/api/v1/complaints/{cmp_id}/status",
        headers=auth_headers(staff["access_token"]),
        json={"status": "Resolved", "note": "Valve replaced and tested."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "Resolved"

    # Student B cannot reopen Student A's complaint
    assert (
        client.post(
            f"/api/v1/complaints/{cmp_id}/reopen",
            headers=auth_headers(stu_b["access_token"]),
            json={"reason": "Not mine"},
        ).status_code
        == 403
    )

    # Student A reopens resolved complaint
    reopened = client.post(
        f"/api/v1/complaints/{cmp_id}/reopen",
        headers=auth_headers(stu_a["access_token"]),
        json={"reason": "Leak started again after 2 hours."},
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "Reopened"


def test_sla_policy_update_admin_only(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    stu = register_student(client, email="sla@vidyapravah.test", roll_number="24CS303")

    assert (
        client.put(
            "/api/v1/complaints/sla-policies",
            headers=auth_headers(stu["access_token"]),
            json={"policies": {"Maintenance": 12}},
        ).status_code
        == 403
    )

    upd = client.put(
        "/api/v1/complaints/sla-policies",
        headers=auth_headers(admin["access_token"]),
        json={"policies": {"Maintenance": 10}},
    )
    assert upd.status_code == 200
    assert upd.json()["Maintenance"] == 10
