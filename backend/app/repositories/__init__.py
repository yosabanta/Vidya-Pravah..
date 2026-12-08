"""Repository layer package (in-memory now, MongoDB-swappable later)."""

from app.repositories.repository_registry import RepositoryRegistry, get_repositories

__all__ = ["RepositoryRegistry", "get_repositories"]
