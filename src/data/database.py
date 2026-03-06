"""Database module — re-exports from repository for backward compat."""

from src.data.repository import create_tables, get_session, init_db

__all__ = ["create_tables", "get_session", "init_db"]
