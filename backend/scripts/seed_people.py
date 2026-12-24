"""Seed the person table with the default household members.

Upserts Jared and Jordan using the Timber theme person colors
(``themes/timber.css``). Idempotent: rows are matched by name, existing
rows are refreshed, missing rows are inserted — running twice creates no
duplicates and never errors.

Usage (from ``backend/``):

    uv run python scripts/seed_people.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alembic.config import Config
from sqlalchemy import select

from alembic import command
from app.core.db import SessionLocal
from app.models.person import Person

# (name, color) — person accent colors from themes/timber.css.
SEED_PEOPLE: list[tuple[str, str]] = [
    ("Jared", "#9c6b15"),
    ("Jordan", "#2f6f68"),
]


def ensure_schema() -> None:
    """Apply pending Alembic migrations so the seed has tables to write to.

    Must be run from ``backend/`` so ``alembic.ini`` is found.
    """
    config = Config("alembic.ini")
    command.upgrade(config, "head")


def seed_people() -> None:
    """Upsert the default household people in the application database.

    Rows are matched by name: existing rows get their color and
    ``is_active`` refreshed, missing rows are inserted.
    """
    with SessionLocal() as session:
        for name, color in SEED_PEOPLE:
            person = session.execute(select(Person).where(Person.name == name)).scalar_one_or_none()
            if person is None:
                session.add(Person(name=name, color=color))
            else:
                person.color = color
                person.is_active = True
        session.commit()


def main() -> None:
    """Ensure the schema is current, then seed the default people."""
    ensure_schema()
    seed_people()
    print(f"Seeded {len(SEED_PEOPLE)} people: {', '.join(name for name, _ in SEED_PEOPLE)}.")


if __name__ == "__main__":
    main()
