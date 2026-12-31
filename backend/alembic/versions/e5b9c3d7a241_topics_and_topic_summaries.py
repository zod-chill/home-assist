"""Topics and topic summaries: topic, topic_summary.

Revision ID: e5b9c3d7a241
Revises: c9f2a4d8e1b7
Create Date: 2026-12-31

Creates the topic-search feature tables: ``topic`` holds the
user-defined search topics (name, query, tolerance level, schedule),
and ``topic_summary`` holds the summarized search results produced by
the scheduler for each topic. Tolerance maps to pipeline behaviour in
``app.services.tolerance``: low = strict (min relevance 0.45, duplicate
similarity 0.60, max 5 results per run), moderate = default (0.30,
0.75, 8), high = permissive (0.15, 0.85, 12). The upgrade and downgrade
are replay-safe: each step checks the current table set first.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5b9c3d7a241"
down_revision: str | None = "c9f2a4d8e1b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _tables() -> set[str]:
    """Return the current table names in the schema."""
    inspector = sa.inspect(op.get_bind())
    return set(inspector.get_table_names())


def upgrade() -> None:
    """Create the topic and topic_summary tables with their indexes."""
    existing = _tables()
    if "topic" not in existing:
        op.create_table(
            "topic",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("name", sa.String(), nullable=False),
            sa.Column("query", sa.String(), nullable=False),
            sa.Column(
                "tolerance",
                sa.String(),
                nullable=False,
                server_default=sa.text("'moderate'"),
            ),
            sa.Column(
                "interval_hours",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("3"),
            ),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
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
            sa.CheckConstraint(
                "tolerance IN ('low', 'moderate', 'high')",
                name="ck_topic_tolerance",
            ),
            sa.CheckConstraint(
                "interval_hours > 0",
                name="ck_topic_interval_hours",
            ),
        )
    if "ix_topic_name" not in {
        index["name"] for index in sa.inspect(op.get_bind()).get_indexes("topic")
    }:
        op.create_index("ix_topic_name", "topic", ["name"], unique=True)
    op.create_index(
        "ix_topic_next_run_at",
        "topic",
        ["next_run_at"],
        unique=False,
        if_not_exists=True,
    )
    if "topic_summary" not in _tables():
        op.create_table(
            "topic_summary",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("topic_id", sa.Uuid(), nullable=False),
            sa.Column("title", sa.String(), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("source", sa.String(), nullable=False),
            sa.Column("link", sa.String(), nullable=False),
            sa.Column(
                "relevance",
                sa.Float(),
                nullable=False,
                server_default=sa.text("0"),
            ),
            sa.Column("content_hash", sa.String(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(["topic_id"], ["topic.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    op.create_index(
        "ix_topic_summary_topic_id",
        "topic_summary",
        ["topic_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_topic_summary_created_at",
        "topic_summary",
        ["created_at"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "uq_topic_summary_topic_content",
        "topic_summary",
        ["topic_id", "content_hash"],
        unique=True,
        if_not_exists=True,
    )


def downgrade() -> None:
    """Drop the topic_summary and topic tables and their indexes."""
    existing = _tables()
    if "topic_summary" in existing:
        op.drop_index("uq_topic_summary_topic_content", table_name="topic_summary")
        op.drop_index("ix_topic_summary_created_at", table_name="topic_summary")
        op.drop_index("ix_topic_summary_topic_id", table_name="topic_summary")
        op.drop_table("topic_summary")
    if "topic" in existing:
        op.drop_index("ix_topic_next_run_at", table_name="topic")
        op.drop_index("ix_topic_name", table_name="topic")
        op.drop_table("topic")
