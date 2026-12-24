"""Alembic migration environment.

Wires Alembic to the application declarative metadata (``Base.metadata``)
and the ``Settings.database_url`` connection string, so migrations run
against the same database the API uses.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.db import Base

# Alembic Config object, provides access to values in alembic.ini.
config = context.config

# Configure Python logging from the file set in alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for 'autogenerate' support.
target_metadata = Base.metadata


def _database_url() -> str:
    """Return the migration database URL.

    Prefers an explicit ``sqlalchemy.url`` (set by callers such as the test
    suite); falls back to the application settings.
    """
    url = config.get_main_option("sqlalchemy.url")
    return url if url else get_settings().database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL and no connection, running
    migrations as 'literal' SQL for use with the ``--sql`` flag.
    """
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode with a real connection."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _database_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        connection.run_sync(do_run_migrations)


def do_run_migrations(connection) -> None:
    """Configure the context against ``connection`` and run the migrations."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
