"""Shared pytest fixtures using an isolated MongoDB test database (never touches production DB)."""

from __future__ import annotations

import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("EXPOSE_MOCK_OTP", "true")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("MONGODB_CONNECT_TIMEOUT_MS", "15000")
os.environ.setdefault("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "15000")
os.environ.setdefault("JWT_SECRET", "test-only-ephemeral-secret-key-do-not-use-in-prod")
os.environ.setdefault(
    "BIOMETRIC_ENCRYPTION_KEY",
    "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
)

from app.config import get_settings  # noqa: E402

_prod_settings = get_settings()
_raw_db_name = _prod_settings.mongodb_db_name
if _raw_db_name.endswith("_pytest_isolated"):
    _PROD_DB_NAME = _raw_db_name[: -len("_pytest_isolated")]
    _TEST_DB_NAME = _raw_db_name
else:
    _PROD_DB_NAME = _raw_db_name
    _TEST_DB_NAME = f"{_raw_db_name}_pytest_isolated"
assert _TEST_DB_NAME != _PROD_DB_NAME, "Test database MUST differ from production database"

os.environ["MONGODB_DB_NAME"] = _TEST_DB_NAME
get_settings.cache_clear()

from app.db.mongo import mongo_manager  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories import get_repositories  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def isolated_test_database() -> None:
    """Connect to isolated MongoDB Atlas test database and drop it cleanly after tests."""
    assert get_settings().mongodb_db_name == _TEST_DB_NAME
    db = mongo_manager.connect(db_name_override=_TEST_DB_NAME)
    assert db.name == _TEST_DB_NAME
    yield
    client = mongo_manager.get_client()
    if client is None:
        mongo_manager.connect(db_name_override=_TEST_DB_NAME)
        client = mongo_manager.get_client()
    if client is not None and _TEST_DB_NAME != _PROD_DB_NAME:
        client.drop_database(_TEST_DB_NAME)
    mongo_manager.close()


@pytest.fixture(autouse=True)
def reset_test_collections() -> None:
    """Ensure every test starts with empty collections inside the isolated test database."""
    db = mongo_manager.get_database()
    assert db.name == _TEST_DB_NAME
    repos = get_repositories()
    repos.reset()
    yield
    if mongo_manager.is_connected():
        assert mongo_manager.get_database().name == _TEST_DB_NAME
        repos.reset()


@pytest.fixture()
def client() -> TestClient:
    """FastAPI TestClient running with isolated test database."""
    test_app = create_app()
    with TestClient(test_app) as test_client:
        yield test_client


def auth_headers(token: str) -> dict[str, str]:
    """Build Authorization Bearer header dict."""
    return {"Authorization": f"Bearer {token}"}


def bootstrap_admin(
    client: TestClient,
    email: str = "admin@vidyapravah.test",
    password: str = "AdminPass123",
    name: str = "Chief Administrator",
) -> dict[str, Any]:
    """Bootstrap initial ADMIN account and return login payload."""
    resp = client.post(
        "/api/v1/auth/bootstrap-admin",
        json={
            "name": name,
            "email": email,
            "password": password,
            "employee_id": "EMP-ADM-01",
            "department": "Administration",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def register_student(
    client: TestClient,
    email: str,
    password: str = "StudentPass123",
    name: str = "Test Student",
    roll_number: str = "24CS001",
    hostel: str | None = "H1",
) -> dict[str, Any]:
    """Publicly register a STUDENT account and return token + user payload."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "roll_number": roll_number,
            "registration_number": f"REG-{roll_number}",
            "department": "CSE",
            "semester": "5",
            "hostel": hostel,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_staff_user(
    client: TestClient,
    admin_token: str,
    role: str,
    email: str,
    password: str = "StaffPass123",
    name: str | None = None,
    hostel: str | None = None,
) -> dict[str, Any]:
    """Provision a role account via Admin API and sign it in to return {user, access_token}."""
    resp = client.post(
        "/api/v1/users/",
        headers=auth_headers(admin_token),
        json={
            "name": name or f"{role.title()} User",
            "email": email,
            "password": password,
            "role": role,
            "hostel": hostel,
            "department": "Campus Ops",
            "employee_id": f"EMP-{role[:4]}-{email[:3].upper()}",
        },
    )
    assert resp.status_code == 201, resp.text
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    return login_resp.json()
