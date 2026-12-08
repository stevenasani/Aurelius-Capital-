"""SQLite engine helper — AURELIUS CAPITAL (Fase 4).

Single place that owns the application database file
``data/aurelius.db`` (SQLite, overridable via ``DATABASE_URL``).
``init_db()`` creates all tables from ``models.Base``; it is
idempotent and never deletes data.
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from .models import Base


def default_db_path() -> Path:
    return Path(__file__).parents[3] / "data" / "aurelius.db"


def get_engine(db_url: str | None = None) -> Engine:
    """Create an engine for ``db_url`` or the default SQLite file."""
    url = db_url or os.getenv("DATABASE_URL")
    if not url:
        path = default_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path}"
    return create_engine(url, future=True)


def init_db(db_url: str | None = None) -> Engine:
    """Create all tables if missing and return the engine."""
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)
    return engine
