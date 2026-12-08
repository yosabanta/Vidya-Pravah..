"""MongoDB Atlas connection lifecycle and index initialization package."""

from app.db.mongo import MongoConnectionManager, mongo_manager

__all__ = ["MongoConnectionManager", "mongo_manager"]
