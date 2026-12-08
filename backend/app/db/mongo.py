"""Centralized MongoDB Atlas connection manager with explicit ping verification."""

from __future__ import annotations

import threading

import certifi
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.core.exceptions import DatabaseUnavailableError
from app.db.indexes import ensure_indexes


class MongoConnectionManager:
    """Thread-safe lifecycle manager for the PyMongo MongoClient and Database handle."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._client: MongoClient | None = None
        self._db: Database | None = None
        self._db_name: str | None = None

    def connect(
        self,
        uri_override: str | None = None,
        db_name_override: str | None = None,
    ) -> Database:
        """Open connection to MongoDB Atlas, verify with ping, and ensure indexes."""
        settings = get_settings()
        uri = (uri_override if uri_override is not None else settings.mongodb_uri).strip()
        db_name = (
            db_name_override if db_name_override is not None else settings.mongodb_db_name
        ).strip()

        if not uri:
            raise DatabaseUnavailableError(
                "MONGODB_URI is not configured. Database connection is required.",
                code="DATABASE_CONFIG_MISSING",
            )
        if not db_name:
            raise DatabaseUnavailableError(
                "MONGODB_DB_NAME is not configured.",
                code="DATABASE_CONFIG_MISSING",
            )

        with self._lock:
            if self._client is not None and self._db is not None and self._db_name == db_name:
                return self._db

            client_kwargs: dict[str, object] = {
                "serverSelectionTimeoutMS": settings.mongodb_server_selection_timeout_ms,
                "connectTimeoutMS": settings.mongodb_connect_timeout_ms,
                "uuidRepresentation": "standard",
            }
            if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
                client_kwargs["tlsCAFile"] = certifi.where()

            try:
                client = MongoClient(uri, **client_kwargs)
                client.admin.command("ping")
                db = client[db_name]
                ensure_indexes(db)
            except PyMongoError as exc:
                if "client" in locals():
                    client.close()
                raise DatabaseUnavailableError(
                    "Unable to connect to MongoDB Atlas or verify server health.",
                    code="DATABASE_CONNECTION_FAILED",
                ) from exc

            self._client = client
            self._db = db
            self._db_name = db_name
            return self._db

    def get_database(self) -> Database:
        """Return active MongoDB Database handle, connecting if not yet initialized."""
        with self._lock:
            if self._db is not None:
                return self._db
        return self.connect()

    def get_client(self) -> MongoClient | None:
        """Return active MongoClient instance, or None if closed."""
        with self._lock:
            return self._client

    def ping(self) -> bool:
        """Verify live connectivity to MongoDB Atlas with a ping command."""
        with self._lock:
            if self._client is None:
                return False
            client = self._client
        try:
            res = client.admin.command("ping")
            return float(res.get("ok", 0)) == 1.0
        except PyMongoError:
            return False

    def is_connected(self) -> bool:
        """Return True if a client handle is currently active and responds to ping."""
        return self.ping()

    def close(self) -> None:
        """Close the active MongoClient cleanly on application shutdown."""
        with self._lock:
            if self._client is not None:
                self._client.close()
            self._client = None
            self._db = None
            self._db_name = None


mongo_manager = MongoConnectionManager()
