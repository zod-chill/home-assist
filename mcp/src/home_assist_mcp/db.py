"""Database session factory for the MCP service.

The MCP server is its own process with its own connection pool, separate
from the backend's. It reads and writes the same tables through the same
service layer, but never shares the backend's engine — so a slow MCP
client can never starve the API, and vice versa.

``session_scope`` is the only way tools touch the database. Tests swap
``SessionLocal`` for a sessionmaker bound to a rolled-back transaction.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from home_assist_mcp.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Yield a database session and always close it on exit.

    Yields:
        A ``Session`` bound to the MCP service engine.
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
