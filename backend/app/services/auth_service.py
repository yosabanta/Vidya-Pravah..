"""Authentication service: student registration, bootstrap admin, login, and logout."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.permissions import Role
from app.core.rate_limit import rate_limiter
from app.core.security import (
    create_access_token,
    hash_password,
    utc_now,
    verify_password,
)
from app.core.validators import normalize_email, validate_password_strength
from app.repositories import RepositoryRegistry
from app.schemas.auth import BootstrapAdminRequest, LoginRequest, RegisterStudentRequest
from app.services.activity_helper import record_activity


def to_public_user(user_doc: dict[str, Any]) -> dict[str, Any]:
    """Strip password_hash and sensitive fields before returning a user object."""
    return {
        "id": user_doc["id"],
        "name": user_doc["name"],
        "email": user_doc["email"],
        "role": user_doc["role"],
        "status": user_doc.get("status", "active"),
        "hostel": user_doc.get("hostel"),
        "room_number": user_doc.get("room_number"),
        "roll_number": user_doc.get("roll_number"),
        "registration_number": user_doc.get("registration_number"),
        "employee_id": user_doc.get("employee_id"),
        "department": user_doc.get("department"),
        "semester": user_doc.get("semester"),
        "cgpa": user_doc.get("cgpa"),
        "phone": user_doc.get("phone"),
        "skills": list(user_doc.get("skills") or []),
        "completed_courses": list(user_doc.get("completed_courses") or []),
        "biometric_enrolled": bool(user_doc.get("biometric_enrolled", False)),
        "biometric_consent": bool(user_doc.get("biometric_consent", False)),
        "created_at": user_doc["created_at"],
        "updated_at": user_doc["updated_at"],
    }


class AuthService:
    """Handles account registration, bootstrap admin creation, login, and JWT revocation."""

    def __init__(self, repos: RepositoryRegistry) -> None:
        self.repos = repos

    def admin_exists(self) -> bool:
        """Return True if at least one ADMIN user is already registered."""
        return self.repos.users.count(filters={"role": Role.ADMIN.value}) > 0

    def register_student(
        self, payload: RegisterStudentRequest, client_ip: str = "local"
    ) -> dict[str, Any]:
        """Register a new STUDENT account publicly (other roles forbidden)."""
        rate_limiter.check(f"auth:register:{client_ip}", max_requests=20, window_seconds=60)
        email = normalize_email(payload.email)
        validate_password_strength(payload.password)

        if self.repos.users.find_one(filters={"email": email}) is not None:
            raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")

        if payload.roll_number:
            roll = payload.roll_number.strip().upper()
            existing_roll = self.repos.users.find_one(
                predicate=lambda u: (u.get("roll_number") or "").upper() == roll
            )
            if existing_roll is not None:
                raise ConflictError("An account with this roll number already exists")
        else:
            roll = None

        now = utc_now().isoformat()
        user_doc = self.repos.users.insert(
            {
                "name": payload.name,
                "email": email,
                "password_hash": hash_password(payload.password),
                "role": Role.STUDENT.value,
                "status": "active",
                "hostel": payload.hostel,
                "room_number": payload.room_number,
                "roll_number": roll,
                "registration_number": payload.registration_number,
                "employee_id": None,
                "department": payload.department,
                "semester": payload.semester,
                "cgpa": payload.cgpa,
                "phone": payload.phone,
                "skills": [],
                "completed_courses": [],
                "biometric_enrolled": False,
                "biometric_consent": False,
                "created_at": now,
                "updated_at": now,
            }
        )
        record_activity(
            self.repos,
            user_doc["id"],
            action="REGISTER",
            module="auth",
            summary="Student account registered",
            target_id=user_doc["id"],
        )
        token, _, expires_at = create_access_token(
            user_doc["id"], user_doc["role"], user_doc["email"]
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": to_public_user(user_doc),
        }

    def bootstrap_admin(
        self, payload: BootstrapAdminRequest, client_ip: str = "local"
    ) -> dict[str, Any]:
        """Allow initial ADMIN account creation ONLY when zero ADMIN accounts exist."""
        rate_limiter.check(f"auth:bootstrap:{client_ip}", max_requests=10, window_seconds=60)
        if self.admin_exists():
            raise ForbiddenError(
                "Initial administrator is already configured. Ask an existing Admin to create staff accounts.",
                code="ADMIN_ALREADY_EXISTS",
            )

        email = normalize_email(payload.email)
        validate_password_strength(payload.password)
        if self.repos.users.find_one(filters={"email": email}) is not None:
            raise ConflictError("An account with this email already exists")

        now = utc_now().isoformat()
        user_doc = self.repos.users.insert(
            {
                "name": payload.name,
                "email": email,
                "password_hash": hash_password(payload.password),
                "role": Role.ADMIN.value,
                "status": "active",
                "hostel": None,
                "room_number": None,
                "roll_number": None,
                "registration_number": None,
                "employee_id": payload.employee_id,
                "department": payload.department or "Administration",
                "semester": None,
                "cgpa": None,
                "phone": None,
                "skills": [],
                "completed_courses": [],
                "biometric_enrolled": False,
                "biometric_consent": False,
                "created_at": now,
                "updated_at": now,
            }
        )
        record_activity(
            self.repos,
            user_doc["id"],
            action="BOOTSTRAP_ADMIN",
            module="auth",
            summary="Initial institutional administrator bootstrapped",
            target_id=user_doc["id"],
        )
        token, _, expires_at = create_access_token(
            user_doc["id"], user_doc["role"], user_doc["email"]
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": to_public_user(user_doc),
        }

    def login(self, payload: LoginRequest, client_ip: str = "local") -> dict[str, Any]:
        """Authenticate a user by email (or institutional roll/employee ID) and password."""
        rate_limiter.check(f"auth:login:{client_ip}", max_requests=15, window_seconds=60)
        identifier = payload.email.strip()
        lowered = identifier.lower()
        uppered = identifier.upper()

        user_doc = self.repos.users.find_one(
            predicate=lambda u: (
                u.get("email", "").lower() == lowered
                or (u.get("roll_number") or "").upper() == uppered
                or (u.get("registration_number") or "").upper() == uppered
                or (u.get("employee_id") or "").upper() == uppered
            )
        )
        if user_doc is None or not verify_password(payload.password, user_doc.get("password_hash", "")):
            raise UnauthorizedError("Invalid credentials", code="INVALID_CREDENTIALS")

        if user_doc.get("status", "active") != "active":
            raise ForbiddenError("Account is inactive. Contact administrator.", code="ACCOUNT_INACTIVE")

        token, _, expires_at = create_access_token(
            user_doc["id"], user_doc["role"], user_doc["email"]
        )
        record_activity(
            self.repos,
            user_doc["id"],
            action="LOGIN",
            module="auth",
            summary="Signed in to VidyaPravah",
            target_id=user_doc["id"],
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": to_public_user(user_doc),
        }

    def logout(self, jti: str, exp_ts: int) -> None:
        """Revoke the current access token until its expiration."""
        self.repos.token_blacklist.revoke(jti, exp_ts)
