"""Recipe image: image and image_content_type columns on recipe.

Revision ID: c9f2a4d8e1b7
Revises: b3f7c2a9d410
Create Date: 2026-12-27

Adds the thumbnail columns to ``recipe``: ``image`` (bytea holding the
raw bytes of the source page image) and ``image_content_type`` (the
Content-Type captured at fetch time). Both are nullable — a recipe whose
image was never captured simply carries NULLs. The upgrade and downgrade
are replay-safe: each step checks the current column set first.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c9f2a4d8e1b7"
down_revision: str | None = "b3f7c2a9d410"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _recipe_columns() -> set[str]:
    """Return the current column names of the ``recipe`` table."""
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns("recipe")}


def upgrade() -> None:
    """Add the image columns to recipe when they are not present yet."""
    columns = _recipe_columns()
    if "image" not in columns:
        op.add_column("recipe", sa.Column("image", sa.LargeBinary(), nullable=True))
    if "image_content_type" not in columns:
        op.add_column("recipe", sa.Column("image_content_type", sa.String(), nullable=True))


def downgrade() -> None:
    """Drop the image columns from recipe when they are present."""
    columns = _recipe_columns()
    if "image_content_type" in columns:
        op.drop_column("recipe", "image_content_type")
    if "image" in columns:
        op.drop_column("recipe", "image")
