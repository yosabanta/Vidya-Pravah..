"""Authentication, bootstrap, persistence across restarts, JWT revocation, and DB failure tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import DatabaseUnavailableError
from app.db.mongo import MongoConnectionManager, mongo_manager
from app.main import create_app
from tests.conftest import auth_headers, bootstrap_admin, register_student


def test_health_and_empty_initial_state(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["storage_mode"] == "mongodb-atlas"
    assert body["database_connected"] is True

    status = client.get("/api/v1/auth/status")
    assert status.status_code == 200
    assert status.json() == {"admin_exists": False}


def test_student_registration_enforces_student_role_only(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Hacker",
            "email": "hack@vidyapravah.test",
            "password": "Password123",
            "role": "ADMIN",
        },
    )
    assert bad.status_code == 422

    ok = register_student(client, email="aarav@vidyapravah.test", roll_number="24CS101")
    assert ok["user"]["role"] == "STUDENT"
    assert "password_hash" not in ok["user"]
    assert "password" not in ok["user"]


def test_bootstrap_admin_works_once_only(client: TestClient) -> None:
    first = bootstrap_admin(client)
    assert first["user"]["role"] == "ADMIN"

    status = client.get("/api/v1/auth/status")
    assert status.json() == {"admin_exists": True}

    second = client.post(
        "/api/v1/auth/bootstrap-admin",
        json={
            "name": "Second Admin",
            "email": "admin2@vidyapravah.test",
            "password": "AdminPass123",
        },
    )
    assert second.status_code == 403


def test_duplicate_email_login_failure_and_logout_revocation(client: TestClient) -> None:
    reg = register_student(client, email="riya@vidyapravah.test", roll_number="24CS102")
    token = reg["access_token"]

    dup = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Riya Dup",
            "email": "riya@vidyapravah.test",
            "password": "StudentPass123",
        },
    )
    assert dup.status_code == 409

    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": "riya@vidyapravah.test", "password": "WrongPassword9"},
    )
    assert wrong.status_code == 401

    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "riya@vidyapravah.test"

    assert client.get("/api/v1/auth/me").status_code == 401

    out = client.post("/api/v1/auth/logout", headers=auth_headers(token))
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth_headers(token)).status_code == 401


def test_user_registration_persists_across_backend_restart() -> None:
    # First app instance registers student & logs out a token
    app_one = create_app()
    with TestClient(app_one) as c1:
        reg = register_student(
            c1,
            email="persist@vidyapravah.test",
            password="PersistPass123",
            roll_number="24CS999",
        )
        assert reg["user"]["email"] == "persist@vidyapravah.test"

    # Simulate backend process restart by closing client and booting a fresh FastAPI instance
    mongo_manager.close()
    app_two = create_app()
    with TestClient(app_two) as c2:
        login = c2.post(
            "/api/v1/auth/login",
            json={"email": "persist@vidyapravah.test", "password": "PersistPass123"},
        )
        assert login.status_code == 200, login.text
        assert login.json()["user"]["roll_number"] == "24CS999"


def test_database_failure_does_not_fallback_to_memory() -> None:
    broken_manager = MongoConnectionManager()
    with pytest.raises(DatabaseUnavailableError):
        broken_manager.connect(uri_override="", db_name_override="vidyapravah_bad")
