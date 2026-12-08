"""Central repository registry backed strictly by MongoDB Atlas repositories."""

from __future__ import annotations

import copy
from functools import lru_cache

from pymongo.errors import PyMongoError

from app.core.exceptions import DatabaseUnavailableError
from app.core.rate_limit import rate_limiter
from app.db.mongo import MongoConnectionManager, mongo_manager
from app.repositories.mongo_repository import (
    MongoCollectionRepository,
    MongoTokenBlacklistRepository,
)

DEFAULT_SLA_POLICIES: dict[str, int] = {
    "Maintenance": 24,
    "Cleanliness": 12,
    "IT": 24,
    "Academic": 48,
    "Food": 6,
    "General": 48,
}


class RepositoryRegistry:
    """Container of all MongoDB-backed domain repositories (zero fallback to in-memory)."""

    def __init__(self, manager: MongoConnectionManager | None = None) -> None:
        self._manager = manager or mongo_manager
        self.users = MongoCollectionRepository("users", prefix="usr", manager=self._manager)
        self.complaints = MongoCollectionRepository("complaints", prefix="cmp", manager=self._manager)
        self.gate_passes = MongoCollectionRepository("gate_passes", prefix="gp", manager=self._manager)
        self.qr_tokens = MongoCollectionRepository("qr_tokens", prefix="qrt", manager=self._manager)
        self.guard_logs = MongoCollectionRepository("guard_logs", prefix="glog", manager=self._manager)
        self.placement_roles = MongoCollectionRepository(
            "placement_roles", prefix="prole", manager=self._manager
        )
        self.skills = MongoCollectionRepository("skills", prefix="skl", manager=self._manager)
        self.courses = MongoCollectionRepository("courses", prefix="crs", manager=self._manager)
        self.attendance_sessions = MongoCollectionRepository(
            "attendance_sessions", prefix="asess", manager=self._manager
        )
        self.attendance_tokens = MongoCollectionRepository(
            "attendance_tokens", prefix="atok", manager=self._manager
        )
        self.attendance_records = MongoCollectionRepository(
            "attendance_records", prefix="arec", manager=self._manager
        )
        self.biometric_enrollments = MongoCollectionRepository(
            "biometric_enrollments", prefix="bio", manager=self._manager
        )
        self.liveness_challenges = MongoCollectionRepository(
            "liveness_challenges", prefix="liv", manager=self._manager
        )
        self.notices = MongoCollectionRepository("notices", prefix="not", manager=self._manager)
        self.materials = MongoCollectionRepository("materials", prefix="mat", manager=self._manager)
        self.help_requests = MongoCollectionRepository(
            "help_requests", prefix="help", manager=self._manager
        )
        self.notifications = MongoCollectionRepository(
            "notifications", prefix="ntf", manager=self._manager
        )
        self.activity_logs = MongoCollectionRepository(
            "activity_logs", prefix="act", manager=self._manager
        )
        self.token_blacklist = MongoTokenBlacklistRepository(manager=self._manager)

    def get_sla_policies(self) -> dict[str, int]:
        """Return SLA policy hours merged with any customized policies saved in MongoDB."""
        result = copy.deepcopy(DEFAULT_SLA_POLICIES)
        try:
            col = self._manager.get_database()["sla_policies"]
            for doc in col.find({}, {"_id": 0}):
                cat = doc.get("category")
                if cat in result and doc.get("hours") is not None:
                    result[cat] = int(doc["hours"])
            return result
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to read SLA policies from MongoDB.") from exc

    def update_sla_policies(self, policies: dict[str, int]) -> dict[str, int]:
        """Persist SLA policy hours per category into MongoDB."""
        try:
            col = self._manager.get_database()["sla_policies"]
            for category, hours in policies.items():
                col.update_one(
                    {"category": category},
                    {"$set": {"category": category, "hours": int(hours)}},
                    upsert=True,
                )
            return self.get_sla_policies()
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to save SLA policies to MongoDB.") from exc

    def reset(self) -> None:
        """Clear all collections (intended strictly for isolated test databases)."""
        self.users.clear()
        self.complaints.clear()
        self.gate_passes.clear()
        self.qr_tokens.clear()
        self.guard_logs.clear()
        self.placement_roles.clear()
        self.skills.clear()
        self.courses.clear()
        self.attendance_sessions.clear()
        self.attendance_tokens.clear()
        self.attendance_records.clear()
        self.biometric_enrollments.clear()
        self.liveness_challenges.clear()
        self.notices.clear()
        self.materials.clear()
        self.help_requests.clear()
        self.notifications.clear()
        self.activity_logs.clear()
        self.token_blacklist.clear()
        try:
            self._manager.get_database()["sla_policies"].delete_many({})
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to clear sla_policies in MongoDB.") from exc
        rate_limiter.clear()


@lru_cache(maxsize=1)
def get_repositories() -> RepositoryRegistry:
    """Return the singleton MongoDB-backed repository registry."""
    return RepositoryRegistry()
