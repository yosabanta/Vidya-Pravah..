"""Campus notices and external academic material link tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import (
    auth_headers,
    bootstrap_admin,
    create_staff_user,
    register_student,
)


def test_notices_audience_filtering_and_permissions(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    warden_h1 = create_staff_user(
        client, admin["access_token"], role="WARDEN", email="nh1@vidyapravah.test", hostel="H1"
    )
    stu_h1 = register_student(
        client, email="nh1_stu@vidyapravah.test", roll_number="24CS701", hostel="H1"
    )
    stu_h2 = register_student(
        client, email="nh2_stu@vidyapravah.test", roll_number="24CS702", hostel="H2"
    )

    # Students cannot create notices
    assert (
        client.post(
            "/api/v1/notices/",
            headers=auth_headers(stu_h1["access_token"]),
            json={"title": "Student Notice", "content": "Unauthorized post"},
        ).status_code
        == 403
    )

    # Warden publishes H1 hostel notice
    created = client.post(
        "/api/v1/notices/",
        headers=auth_headers(warden_h1["access_token"]),
        json={
            "title": "H1 Water Tank Cleaning",
            "content": "Scheduled maintenance from 14:00 to 16:00.",
            "category": "Hostel",
            "target_roles": ["STUDENT"],
            "hostel": "H1",
        },
    )
    assert created.status_code == 201

    h1_feed = client.get("/api/v1/notices/", headers=auth_headers(stu_h1["access_token"]))
    h2_feed = client.get("/api/v1/notices/", headers=auth_headers(stu_h2["access_token"]))
    assert len(h1_feed.json()) == 1
    assert len(h2_feed.json()) == 0


def test_materials_external_url_validation_and_role_restriction(client: TestClient) -> None:
    admin = bootstrap_admin(client)
    teacher = create_staff_user(
        client, admin["access_token"], role="TEACHER", email="mat_t@vidyapravah.test"
    )
    stu = register_student(
        client, email="mat_stu@vidyapravah.test", roll_number="24CS703"
    )

    # Students cannot upload materials
    assert (
        client.post(
            "/api/v1/materials/",
            headers=auth_headers(stu["access_token"]),
            json={
                "title": "Notes",
                "subject": "OS",
                "external_url": "https://example.org/notes.pdf",
            },
        ).status_code
        == 403
    )

    # Invalid URL rejected
    assert (
        client.post(
            "/api/v1/materials/",
            headers=auth_headers(teacher["access_token"]),
            json={
                "title": "Bad Link",
                "subject": "OS",
                "external_url": "javascript:alert(1)",
            },
        ).status_code
        == 422
    )

    ok = client.post(
        "/api/v1/materials/",
        headers=auth_headers(teacher["access_token"]),
        json={
            "title": "Operating Systems Unit 3",
            "subject": "Operating Systems",
            "semester": "5",
            "department": "CSE",
            "resource_type": "PDF",
            "external_url": "https://example.org/os-unit3.pdf",
        },
    )
    assert ok.status_code == 201
    listing = client.get("/api/v1/materials/", headers=auth_headers(stu["access_token"]))
    assert len(listing.json()) == 1
