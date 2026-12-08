"""Help-a-Friend request document model definition."""

from __future__ import annotations

from typing import TypedDict


class HelpRequestDocument(TypedDict, total=False):
    id: str
    requester_id: str
    requester_name: str
    requester_roll: str | None
    friend_name: str
    friend_identifier: str
    help_type: str
    details: str
    otp_hash: str
    otp_expires_at: str
    attempts: int
    max_attempts: int
    status: str
    verified_at: str | None
    created_at: str
