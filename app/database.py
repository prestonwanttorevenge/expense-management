"""Compatibility wrapper re-exporting SQLite helpers from app.db.sqlite."""

from app.db.sqlite import connect_db, init_db

__all__ = ["connect_db", "init_db"]
