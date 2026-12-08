"""Placement readiness weighted skill formula, separate CGPA evaluation, and role/course catalog tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, bootstrap_admin, register_student


def test_placement_weighted_readiness_formula_and_separate_cgpa(
    client: TestClient,
) -> None:
    admin = bootstrap_admin(client)
    stu = register_student(
        client, email="place@vidyapravah.test", roll_number="24CS501"
    )

    # Admin creates skills
    s_py = client.post(
        "/api/v1/placement/skills",
        headers=auth_headers(admin["access_token"]),
        json={"name": "Python", "category": "Programming"},
    ).json()
    s_sql = client.post(
        "/api/v1/placement/skills",
        headers=auth_headers(admin["access_token"]),
        json={"name": "SQL", "category": "Data"},
    ).json()
    s_api = client.post(
        "/api/v1/placement/skills",
        headers=auth_headers(admin["access_token"]),
        json={"name": "FastAPI", "category": "Programming"},
    ).json()

    # Admin creates course mapped to missing FastAPI skill
    client.post(
        "/api/v1/placement/courses",
        headers=auth_headers(admin["access_token"]),
        json={
            "title": "Modern FastAPI Engineering",
            "provider": "Coursera",
            "url": "https://example.org/fastapi-course",
            "duration_hours": 14,
            "skill_ids": [s_api["id"]],
        },
    )

    # Admin creates weighted placement role (weights: 30 + 20 + 50 = 100; min_cgpa = 7.5)
    role_resp = client.post(
        "/api/v1/placement/roles",
        headers=auth_headers(admin["access_token"]),
        json={
            "title": "Backend Engineer",
            "company": "Acme Tech",
            "package_lpa": 14.0,
            "min_cgpa": 7.5,
            "required_skills": [
                {"skill_id": s_py["id"], "skill_name": "Python", "weight": 30},
                {"skill_id": s_sql["id"], "skill_name": "SQL", "weight": 20},
                {"skill_id": s_api["id"], "skill_name": "FastAPI", "weight": 50},
            ],
        },
    )
    assert role_resp.status_code == 201

    # Non-admin blocked from creating role
    assert (
        client.post(
            "/api/v1/placement/roles",
            headers=auth_headers(stu["access_token"]),
            json={
                "title": "Hack Role",
                "company": "Hack Co",
                "min_cgpa": 5.0,
                "required_skills": [{"skill_id": s_py["id"], "weight": 10}],
            },
        ).status_code
        == 403
    )

    # Student updates skills (Python + SQL -> 50/100 = 50.0%) and CGPA 6.8 (< 7.5)
    upd = client.put(
        "/api/v1/placement/student-skills",
        headers=auth_headers(stu["access_token"]),
        json={"skills": ["Python", "SQL"], "cgpa": 6.8},
    )
    assert upd.status_code == 200
    roles_out = upd.json()["roles"]
    assert len(roles_out) == 1
    b = roles_out[0]
    assert b["readiness_percent"] == 50.0
    assert b["matched_weight"] == 50.0
    assert b["total_weight"] == 100.0
    assert b["cgpa_eligible"] is False
    assert b["missing_skills"] == ["FastAPI"]
    assert len(b["recommended_courses"]) == 1
    assert b["recommended_courses"][0]["title"] == "Modern FastAPI Engineering"
