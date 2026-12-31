"""Recipes and shopping list: recipe, recipe_ingredient, shopping_list_item.

Revision ID: b3f7c2a9d410
Revises: 8710fa1be010
Create Date: 2026-12-26

Creates the recipe feature tables (task 14a): ``recipe`` for extracted
recipes, ``recipe_ingredient`` for their ingredient lines (cascade on
recipe delete), and ``shopping_list_item`` for the single shared grocery
list, ordered by ``created_at``.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b3f7c2a9d410"
down_revision: str | None = "8710fa1be010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the recipe and shopping-list tables with their indexes."""
    op.create_table(
        "recipe",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("directions", sa.Text(), nullable=False),
        sa.Column("servings", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "recipe_ingredient",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("recipe_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["recipe_id"], ["recipe.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_recipe_ingredient_recipe_id",
        "recipe_ingredient",
        ["recipe_id"],
        unique=False,
    )
    op.create_table(
        "shopping_list_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(), nullable=True),
        sa.Column("done", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_shopping_list_item_created_at",
        "shopping_list_item",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the shopping-list and recipe tables and their indexes."""
    op.drop_index("ix_shopping_list_item_created_at", table_name="shopping_list_item")
    op.drop_table("shopping_list_item")
    op.drop_index("ix_recipe_ingredient_recipe_id", table_name="recipe_ingredient")
    op.drop_table("recipe_ingredient")
    op.drop_table("recipe")
