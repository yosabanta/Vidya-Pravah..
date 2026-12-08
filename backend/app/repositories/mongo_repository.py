"""MongoDB-backed PyMongo implementations of the repository contracts."""

from __future__ import annotations

import copy
import secrets
from datetime import datetime, timezone
from typing import Any, Callable

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.exceptions import ConflictError, DatabaseUnavailableError
from app.db.mongo import MongoConnectionManager
from app.repositories.base import (
    AbstractCollectionRepository,
    AbstractTokenBlacklistRepository,
)


def _strip_mongo_id(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    cleaned = dict(doc)
    cleaned.pop("_id", None)
    return cleaned


class MongoCollectionRepository(AbstractCollectionRepository):
    """PyMongo collection wrapper preserving service-layer isolation and atomic updates."""

    def __init__(
        self,
        collection_name: str,
        prefix: str,
        manager: MongoConnectionManager,
    ) -> None:
        self._collection_name = collection_name
        self._prefix = prefix
        self._manager = manager

    def _col(self) -> Collection:
        return self._manager.get_database()[self._collection_name]

    def _new_id(self) -> str:
        return f"{self._prefix}_{secrets.token_hex(8)}"

    def insert(self, document: dict[str, Any]) -> dict[str, Any]:
        stored = copy.deepcopy(document)
        stored.pop("_id", None)
        doc_id = stored.get("id") or self._new_id()
        stored["id"] = str(doc_id)
        try:
            self._col().insert_one(copy.deepcopy(stored))
            return stored
        except DuplicateKeyError as exc:
            raise ConflictError("Duplicate record violates unique constraint.") from exc
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to insert record into MongoDB.") from exc

    def get_by_id(self, doc_id: str) -> dict[str, Any] | None:
        try:
            doc = self._col().find_one({"id": doc_id}, {"_id": 0})
            return _strip_mongo_id(doc)
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to query MongoDB.") from exc

    def find_one(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
    ) -> dict[str, Any] | None:
        query = dict(filters) if filters else {}
        try:
            if predicate is None:
                doc = self._col().find_one(query, {"_id": 0})
                return _strip_mongo_id(doc)

            cursor = self._col().find(query, {"_id": 0})
            for doc in cursor:
                cleaned = _strip_mongo_id(doc)
                if cleaned is not None and predicate(cleaned):
                    return cleaned
            return None
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to query MongoDB.") from exc

    def find_many(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
        sort_key: str | None = None,
        reverse: bool = False,
    ) -> list[dict[str, Any]]:
        query = dict(filters) if filters else {}
        try:
            cursor = self._col().find(query, {"_id": 0})
            if sort_key and predicate is None:
                direction = DESCENDING if reverse else ASCENDING
                cursor = cursor.sort(sort_key, direction)

            results = []
            for doc in cursor:
                cleaned = _strip_mongo_id(doc)
                if cleaned is not None and (predicate is None or predicate(cleaned)):
                    results.append(cleaned)

            if sort_key and predicate is not None:
                results.sort(key=lambda item: str(item.get(sort_key) or ""), reverse=reverse)
            return results
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to list records from MongoDB.") from exc

    def update_by_id(self, doc_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        clean_updates = {k: copy.deepcopy(v) for k, v in updates.items() if k not in {"id", "_id"}}
        if not clean_updates:
            return self.get_by_id(doc_id)
        try:
            updated = self._col().find_one_and_update(
                {"id": doc_id},
                {"$set": clean_updates},
                projection={"_id": 0},
                return_document=ReturnDocument.AFTER,
            )
            return _strip_mongo_id(updated)
        except DuplicateKeyError as exc:
            raise ConflictError("Update violates unique constraint.") from exc
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to update record in MongoDB.") from exc

    def find_one_and_update_atomic(
        self, filters: dict[str, Any], updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        clean_updates = {k: copy.deepcopy(v) for k, v in updates.items() if k not in {"id", "_id"}}
        try:
            updated = self._col().find_one_and_update(
                dict(filters),
                {"$set": clean_updates},
                projection={"_id": 0},
                return_document=ReturnDocument.AFTER,
            )
            return _strip_mongo_id(updated)
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed atomic update in MongoDB.") from exc

    def replace_by_id(self, doc_id: str, document: dict[str, Any]) -> dict[str, Any] | None:
        replaced = copy.deepcopy(document)
        replaced.pop("_id", None)
        replaced["id"] = doc_id
        try:
            doc = self._col().find_one_and_replace(
                {"id": doc_id},
                replaced,
                projection={"_id": 0},
                return_document=ReturnDocument.AFTER,
            )
            return _strip_mongo_id(doc)
        except DuplicateKeyError as exc:
            raise ConflictError("Replace violates unique constraint.") from exc
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to replace record in MongoDB.") from exc

    def delete_by_id(self, doc_id: str) -> bool:
        try:
            res = self._col().delete_one({"id": doc_id})
            return res.deleted_count > 0
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to delete record from MongoDB.") from exc

    def count(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
    ) -> int:
        query = dict(filters) if filters else {}
        try:
            if predicate is None:
                return int(self._col().count_documents(query))
            return sum(1 for doc in self.find_many(filters=query) if predicate(doc))
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to count records in MongoDB.") from exc

    def clear(self) -> None:
        try:
            self._col().delete_many({})
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to clear MongoDB collection.") from exc


class MongoTokenBlacklistRepository(AbstractTokenBlacklistRepository):
    """MongoDB-persisted JWT revocation store with automatic TTL expiration cleanup."""

    def __init__(self, manager: MongoConnectionManager) -> None:
        self._manager = manager

    def _col(self) -> Collection:
        return self._manager.get_database()["token_blacklist"]

    def revoke(self, jti: str, expires_at_ts: int) -> None:
        try:
            self._col().update_one(
                {"jti": jti},
                {
                    "$setOnInsert": {
                        "jti": jti,
                        "expires_at_ts": expires_at_ts,
                        "expires_at_dt": datetime.fromtimestamp(expires_at_ts, tz=timezone.utc),
                    }
                },
                upsert=True,
            )
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to revoke JWT token in MongoDB.") from exc

    def is_revoked(self, jti: str) -> bool:
        try:
            return self._col().find_one({"jti": jti}, {"_id": 1}) is not None
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to check revoked token in MongoDB.") from exc

    def clear(self) -> None:
        try:
            self._col().delete_many({})
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Failed to clear token blacklist in MongoDB.") from exc
