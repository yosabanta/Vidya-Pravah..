"""Abstract repository contracts implemented by MongoDB repositories."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Callable


class AbstractCollectionRepository(ABC):
    """Generic document collection contract modeled for MongoDB / PyMongo."""

    @abstractmethod
    def insert(self, document: dict[str, Any]) -> dict[str, Any]:
        """Insert a document and return a copy with its assigned string id."""

    @abstractmethod
    def get_by_id(self, doc_id: str) -> dict[str, Any] | None:
        """Fetch one document by id, or None."""

    @abstractmethod
    def find_one(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
    ) -> dict[str, Any] | None:
        """Return the first document matching filters/predicate, or None."""

    @abstractmethod
    def find_many(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
        sort_key: str | None = None,
        reverse: bool = False,
    ) -> list[dict[str, Any]]:
        """Return all matching documents, optionally sorted."""

    @abstractmethod
    def update_by_id(self, doc_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """Apply partial field updates to a document by id and return updated copy."""

    @abstractmethod
    def find_one_and_update_atomic(
        self, filters: dict[str, Any], updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Atomically match filters and apply $set updates, returning the updated document."""

    @abstractmethod
    def replace_by_id(self, doc_id: str, document: dict[str, Any]) -> dict[str, Any] | None:
        """Replace an entire document by id and return updated copy."""

    @abstractmethod
    def delete_by_id(self, doc_id: str) -> bool:
        """Delete document by id; return True if deleted."""

    @abstractmethod
    def count(
        self,
        filters: dict[str, Any] | None = None,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
    ) -> int:
        """Count matching documents."""

    @abstractmethod
    def clear(self) -> None:
        """Remove all documents from the collection."""


class AbstractTokenBlacklistRepository(ABC):
    """Contract for revoked JWT token identifiers (jti)."""

    @abstractmethod
    def revoke(self, jti: str, expires_at_ts: int) -> None:
        """Record a revoked token jti until its natural expiry."""

    @abstractmethod
    def is_revoked(self, jti: str) -> bool:
        """Return True if jti has been revoked."""

    @abstractmethod
    def clear(self) -> None:
        """Clear all revoked entries."""
