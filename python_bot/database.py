"""Database helpers used by the Python Telegram bot."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.ext.automap import automap_base
from sqlalchemy.orm import Session, sessionmaker

from .config import CONFIG

Base = automap_base()
_session_factory: sessionmaker[Session] | None = None


def init_engine(echo: bool = False) -> Engine:
    """Initialise the SQLAlchemy engine and automap metadata."""

    global _session_factory

    engine = create_engine(CONFIG.database.url, echo=echo, future=True)
    Base.prepare(autoload_with=engine)
    _session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    return engine


def get_session() -> Session:
    """Return a SQLAlchemy session, initialising the engine on first use."""

    global _session_factory
    if _session_factory is None:
        init_engine()
    assert _session_factory is not None  # nosec - validated above
    return _session_factory()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transaction scope around a series of operations."""
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def resolve_model(*candidates: str):
    """Resolve a reflected ORM model from a collection of possible table names."""
    # Ensure metadata is prepared
    global _session_factory
    if _session_factory is None:
        init_engine()
    for name in candidates:
        try:
            return getattr(Base.classes, name)
        except AttributeError:
            continue
    available = ", ".join(sorted(Base.classes.keys()))
    raise RuntimeError(f"Unable to resolve model for candidates {candidates}. Available: {available}")
