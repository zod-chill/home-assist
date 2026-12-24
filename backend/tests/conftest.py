"""Shared pytest fixtures for the backend test suite.

The HTTP fixtures (``app``, ``client``) need no database. The database
fixtures create a dedicated ``test_home_assist`` database for the session
(the ``home_assist`` role has CREATEDB), apply the Alembic baseline to it,
and give each test a session that rolls back on teardown — so tests never
need ``make db-up`` and never see each other's data.
"""

from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import get_settings
from app.main import create_app

TEST_DATABASE_NAME = "test_home_assist"
TEST_DATABASE_URL = (
    f"postgresql+psycopg://home_assist:home_assist@localhost:5432/{TEST_DATABASE_NAME}"
)
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _admin_dsn() -> str:
    """Return a psycopg DSN for the ``postgres`` maintenance database."""
    url = make_url(get_settings().database_url).set(database="postgres")
    return url.render_as_string(hide_password=False).replace("+psycopg", "")


def _drop_test_database() -> None:
    """Drop the test database, terminating any backends still using it."""
    with psycopg.connect(_admin_dsn()) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                f"WHERE datname = '{TEST_DATABASE_NAME}' AND pid <> pg_backend_pid()"
            )
            cur.execute(f'DROP DATABASE IF EXISTS "{TEST_DATABASE_NAME}"')


def _create_test_database() -> None:
    """Create the test database owned by ``home_assist``."""
    with psycopg.connect(_admin_dsn()) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{TEST_DATABASE_NAME}" OWNER home_assist')


@pytest.fixture(scope="session")
def test_database_url() -> Iterator[str]:
    """Create a dedicated test database for the session and drop it after."""
    _drop_test_database()
    _create_test_database()
    yield TEST_DATABASE_URL
    _drop_test_database()


@pytest.fixture(scope="session")
def migrated_test_database(test_database_url: str) -> Iterator[None]:
    """Apply the Alembic baseline migration to the test database."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(config, "head")
    yield


@pytest.fixture()
def db_session(migrated_test_database: None, test_database_url: str) -> Iterator[Session]:
    """Yield a database session that rolls back after each test.

    Each test runs inside a single transaction that is rolled back on
    teardown, so tests never see each other's data.
    """
    engine: Engine = create_engine(test_database_url)
    connection: Connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection)()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture()
def app():
    """Create a fresh FastAPI application instance for each test."""
    return create_app()


@pytest.fixture()
def client(app):
    """Provide a TestClient bound to the application under test."""
    with TestClient(app) as test_client:
        yield test_client
