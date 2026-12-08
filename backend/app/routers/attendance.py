"""Attendance session, Segno QR rotation, check-in, manual fallback, biometric AES-256-GCM & liveness routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.permissions import Role
from app.dependencies import get_current_user, get_repos, require_roles
from app.repositories import RepositoryRegistry
from app.schemas.attendance import (
    AdminBiometricSummaryItem,
    AttendanceCheckInRequest,
    AttendanceQrResponse,
    AttendanceRecordResponse,
    AttendanceSessionCreateRequest,
    AttendanceSessionResponse,
    AttendanceValidateTokenRequest,
    BiometricConsentRequest,
    BiometricEnrollRequest,
    BiometricStatusResponse,
    BiometricVerifyRequest,
    BiometricVerifyResponse,
    LivenessChallengeResponse,
    LivenessVerifyRequest,
    LivenessVerifyResponse,
    ManualAttendanceMarkRequest,
)
from app.services.attendance_service import AttendanceService
from app.services.biometric_service import BiometricService

router = APIRouter(prefix="/attendance", tags=["Attendance & Biometrics"])


@router.get("/sessions", response_model=list[AttendanceSessionResponse])
def list_sessions(
    current_user: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN, Role.STUDENT)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return AttendanceService(repos).list_sessions(current_user)


@router.post(
    "/sessions",
    response_model=AttendanceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    payload: AttendanceSessionCreateRequest,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).create_session(conductor, payload)


@router.get("/sessions/{session_id}/qr", response_model=AttendanceQrResponse)
def get_session_qr(
    session_id: str,
    image_format: str = Query(default="json", pattern="^(json|svg)$"),
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> Any:
    qr_data = AttendanceService(repos).get_session_qr(conductor, session_id)
    if image_format == "svg":
        return Response(content=qr_data["qr_svg"], media_type="image/svg+xml")
    return qr_data


@router.post("/sessions/{session_id}/rotate-token", response_model=AttendanceSessionResponse)
def rotate_token(
    session_id: str,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).rotate_token(conductor, session_id)


@router.post("/sessions/{session_id}/close", response_model=AttendanceSessionResponse)
def close_session(
    session_id: str,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).close_session(conductor, session_id)


@router.get("/sessions/{session_id}/records", response_model=list[AttendanceRecordResponse])
def get_session_records(
    session_id: str,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return AttendanceService(repos).get_session_records(conductor, session_id)


@router.post(
    "/sessions/{session_id}/manual-mark",
    response_model=AttendanceRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def manual_mark_attendance(
    session_id: str,
    payload: ManualAttendanceMarkRequest,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).manual_mark_attendance(conductor, session_id, payload)


@router.get("/sessions/{session_id}/export.csv")
def export_session_csv(
    session_id: str,
    conductor: dict[str, Any] = Depends(
        require_roles(Role.TEACHER, Role.LAB_ASSISTANT, Role.ADMIN)
    ),
    repos: RepositoryRegistry = Depends(get_repos),
) -> Response:
    csv_body, filename = AttendanceService(repos).export_session_csv(conductor, session_id)
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/validate-token")
def validate_attendance_token(
    payload: AttendanceValidateTokenRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).validate_token(student_user, payload.token)


@router.post(
    "/check-in",
    response_model=AttendanceRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def check_in(
    payload: AttendanceCheckInRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return AttendanceService(repos).check_in(student_user, payload)


@router.get("/my-records", response_model=list[AttendanceRecordResponse])
def my_records(
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return AttendanceService(repos).list_my_records(student_user)


@router.get("/biometric/status", response_model=BiometricStatusResponse)
def get_biometric_status(
    current_user: dict[str, Any] = Depends(get_current_user),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).get_status(current_user)


@router.get("/biometric/admin-overview", response_model=list[AdminBiometricSummaryItem])
def admin_biometric_overview(
    admin_user: dict[str, Any] = Depends(require_roles(Role.ADMIN)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> list[dict[str, Any]]:
    return BiometricService(repos).admin_list_statuses(admin_user)


@router.post("/biometric/consent", response_model=BiometricStatusResponse)
def set_biometric_consent(
    payload: BiometricConsentRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).set_consent(student_user, payload)


@router.post("/biometric/enroll", response_model=BiometricStatusResponse)
def enroll_biometric_template(
    payload: BiometricEnrollRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).enroll(student_user, payload, allow_reenroll=False)


@router.post("/biometric/re-enroll", response_model=BiometricStatusResponse)
def reenroll_biometric_template(
    payload: BiometricEnrollRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).enroll(student_user, payload, allow_reenroll=True)


@router.post("/liveness/challenge", response_model=LivenessChallengeResponse)
def create_liveness_challenge(
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).create_liveness_challenge(student_user)


@router.post("/liveness/verify", response_model=LivenessVerifyResponse)
def verify_liveness_challenge(
    payload: LivenessVerifyRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).verify_liveness_challenge(student_user, payload)


@router.post("/biometric/verify", response_model=BiometricVerifyResponse)
def verify_biometric_identity(
    payload: BiometricVerifyRequest,
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).verify_face(student_user, payload)


@router.delete("/biometric", response_model=BiometricStatusResponse)
def delete_biometric_data(
    student_user: dict[str, Any] = Depends(require_roles(Role.STUDENT)),
    repos: RepositoryRegistry = Depends(get_repos),
) -> dict[str, Any]:
    return BiometricService(repos).delete_biometric_data(student_user)
