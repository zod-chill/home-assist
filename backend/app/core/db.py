"""Database engine, session factory, declarative base, and request-scoped session.

The engine is created once per process from ``Settings.database_url``.
FastAPI routes obtain a ``Session`` through the ``get_db`` dependency; the
session is closed when the request ends, returning the connection to the
pool.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base class for all ORM models.

    Every model in ``app.models`` subclasses this; its ``metadata`` is the
    single source of truth Alembic reads for migrations.
    """


engine = create_engine(get_settings().database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session scoped to a single FastAPI request.

    The session is always closed on exit, so the underlying connection is
    returned to the pool even when a route raises.

    Yields:
        A ``Session`` bound to the application database engine.
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
