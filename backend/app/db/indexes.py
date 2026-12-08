"""MongoDB collection index definitions for VidyaPravah."""

from __future__ import annotations

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database


def ensure_indexes(db: Database) -> None:
    """Create indexes idempotently across all VidyaPravah collections without seeding data."""
    users_col = db["users"]
    if "uq_users_roll_number_sparse" in users_col.index_information():
        users_col.drop_index("uq_users_roll_number_sparse")

    users_col.create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_users_id"),
            IndexModel([("email", ASCENDING)], unique=True, name="uq_users_email"),
            IndexModel(
                [("roll_number", ASCENDING)],
                unique=True,
                partialFilterExpression={"roll_number": {"$type": "string"}},
                name="uq_users_roll_number_partial",
            ),
            IndexModel([("role", ASCENDING)], name="idx_users_role"),
            IndexModel([("hostel", ASCENDING)], name="idx_users_hostel"),
            IndexModel([("status", ASCENDING)], name="idx_users_status"),
        ]
    )

    db["complaints"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_complaints_id"),
            IndexModel([("created_by", ASCENDING)], name="idx_complaints_created_by"),
            IndexModel([("assigned_to", ASCENDING)], name="idx_complaints_assigned_to"),
            IndexModel([("scope", ASCENDING), ("hostel", ASCENDING)], name="idx_complaints_scope_hostel"),
            IndexModel([("status", ASCENDING)], name="idx_complaints_status"),
            IndexModel([("created_at", DESCENDING)], name="idx_complaints_created_at"),
        ]
    )

    db["gate_passes"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_gate_passes_id"),
            IndexModel([("student_id", ASCENDING)], name="idx_gate_passes_student_id"),
            IndexModel([("hostel", ASCENDING)], name="idx_gate_passes_hostel"),
            IndexModel([("status", ASCENDING)], name="idx_gate_passes_status"),
            IndexModel([("created_at", DESCENDING)], name="idx_gate_passes_created_at"),
        ]
    )

    qr_tokens_col = db["qr_tokens"]
    if "uq_qr_tokens_token" in qr_tokens_col.index_information():
        qr_tokens_col.drop_index("uq_qr_tokens_token")
    qr_tokens_col.create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_qr_tokens_id"),
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uq_qr_tokens_token_hash"),
            IndexModel([("gate_pass_id", ASCENDING)], name="idx_qr_tokens_gate_pass_id"),
            IndexModel([("status", ASCENDING)], name="idx_qr_tokens_status"),
        ]
    )

    db["guard_logs"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_guard_logs_id"),
            IndexModel([("gate_pass_id", ASCENDING)], name="idx_guard_logs_gate_pass_id"),
            IndexModel([("hostel", ASCENDING)], name="idx_guard_logs_hostel"),
            IndexModel([("timestamp", DESCENDING)], name="idx_guard_logs_timestamp"),
        ]
    )

    db["placement_roles"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_placement_roles_id"),
            IndexModel([("status", ASCENDING)], name="idx_placement_roles_status"),
        ]
    )

    db["skills"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_skills_id"),
            IndexModel([("name", ASCENDING)], unique=True, name="uq_skills_name"),
        ]
    )

    db["courses"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_courses_id"),
        ]
    )

    db["attendance_sessions"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_att_sessions_id"),
            IndexModel([("created_by", ASCENDING)], name="idx_att_sessions_created_by"),
            IndexModel([("assigned_to", ASCENDING)], name="idx_att_sessions_assigned_to"),
            IndexModel([("status", ASCENDING)], name="idx_att_sessions_status"),
        ]
    )

    att_tokens_col = db["attendance_tokens"]
    if "uq_att_tokens_token" in att_tokens_col.index_information():
        att_tokens_col.drop_index("uq_att_tokens_token")
    att_tokens_col.create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_att_tokens_id"),
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uq_att_tokens_token_hash"),
            IndexModel([("session_id", ASCENDING), ("active", ASCENDING)], name="idx_att_tokens_session_active"),
        ]
    )

    db["attendance_records"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_att_records_id"),
            IndexModel(
                [("session_id", ASCENDING), ("student_id", ASCENDING)],
                unique=True,
                name="uq_att_records_session_student",
            ),
            IndexModel([("student_id", ASCENDING)], name="idx_att_records_student_id"),
        ]
    )

    db["biometric_enrollments"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_biometric_id"),
            IndexModel([("student_id", ASCENDING)], unique=True, name="uq_biometric_student_id"),
            IndexModel([("enrollment_status", ASCENDING)], name="idx_biometric_status"),
        ]
    )

    db["liveness_challenges"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_liveness_id"),
            IndexModel([("student_id", ASCENDING), ("status", ASCENDING)], name="idx_liveness_student_status"),
            IndexModel(
                [("expires_at_dt", ASCENDING)],
                expireAfterSeconds=0,
                name="ttl_liveness_expires_at",
            ),
        ]
    )

    db["notices"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_notices_id"),
            IndexModel([("created_by", ASCENDING)], name="idx_notices_created_by"),
            IndexModel([("hostel", ASCENDING)], name="idx_notices_hostel"),
            IndexModel([("created_at", DESCENDING)], name="idx_notices_created_at"),
        ]
    )

    db["materials"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_materials_id"),
            IndexModel([("subject", ASCENDING)], name="idx_materials_subject"),
            IndexModel([("semester", ASCENDING)], name="idx_materials_semester"),
            IndexModel([("department", ASCENDING)], name="idx_materials_department"),
        ]
    )

    db["help_requests"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_help_requests_id"),
            IndexModel([("requester_id", ASCENDING)], name="idx_help_requests_requester_id"),
        ]
    )

    db["notifications"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_notifications_id"),
            IndexModel(
                [("user_id", ASCENDING), ("read", ASCENDING), ("created_at", DESCENDING)],
                name="idx_notifications_user_read_created",
            ),
        ]
    )

    db["activity_logs"].create_indexes(
        [
            IndexModel([("id", ASCENDING)], unique=True, name="uq_activity_logs_id"),
            IndexModel(
                [("user_id", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_activity_logs_user_timestamp",
            ),
        ]
    )

    db["sla_policies"].create_indexes(
        [
            IndexModel([("category", ASCENDING)], unique=True, name="uq_sla_category"),
        ]
    )

    db["token_blacklist"].create_indexes(
        [
            IndexModel([("jti", ASCENDING)], unique=True, name="uq_blacklist_jti"),
            IndexModel(
                [("expires_at_dt", ASCENDING)],
                expireAfterSeconds=0,
                name="ttl_blacklist_expires_at",
            ),
        ]
    )
