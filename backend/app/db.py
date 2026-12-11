from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.config import DATABASE_URL


def make_engine(url: str = DATABASE_URL):
    """A SQLAlchemy engine for the database URL."""
    return create_engine(url)


def make_session(url: str = DATABASE_URL) -> Session:
    """A new session on its own engine; use it in a `with` block."""
    return Session(make_engine(url))


_engine = None


def get_session():
    """FastAPI dependency: one session per request, engine created on first use."""
    global _engine
    if _engine is None:
        _engine = make_engine()
    with Session(_engine) as session:
        yield session
