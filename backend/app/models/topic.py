"""Topic-search models — user-defined topics and their summarized results."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class TopicTolerance(enum.StrEnum):
    """How much duplicate/low-signal noise a topic tolerates.

    ``LOW`` is strict (few results, high relevance bar, aggressive
    dedup), ``MODERATE`` is the default, ``HIGH`` is permissive (more
    results, lower bar, only near-identical items are dropped). The
    mapping to concrete thresholds lives in ``app.services.tolerance``.
    """

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class Topic(Base):
    """A user-defined search topic the scheduler searches on a cadence.

    ``tolerance`` picks the dedup/relevance profile applied at run time;
    ``interval_hours`` is the schedule cadence; ``next_run_at`` is when
    the topic is due (NULL means never scheduled — the service sets it
    on create/enable).

    Attributes:
        id: Primary key.
        name: Unique display name.
        query: The search query sent to the provider.
        tolerance: Noise-tolerance profile (default ``moderate``).
        interval_hours: Schedule cadence in hours (default 3).
        enabled: Whether the scheduler picks this topic up.
        next_run_at: When the topic is next due, if scheduled.
        last_run_at: When the topic last ran, if ever.
        created_at: Row creation timestamp (UTC).
        updated_at: Last-update timestamp (UTC), bumped on every write.
        summaries: The topic's stored summaries (cascade on delete).
    """

    __tablename__ = "topic"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    query: Mapped[str] = mapped_column(String, nullable=False)
    tolerance: Mapped[TopicTolerance] = mapped_column(
        Enum(TopicTolerance, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=TopicTolerance.MODERATE,
        server_default="moderate",
    )
    interval_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default="3"
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    summaries: Mapped[list["TopicSummary"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="TopicSummary.created_at.desc()",
    )


class TopicSummary(Base):
    """One summarized search result stored for a topic.

    ``relevance`` is the 0..1 score the run pipeline assigned (query-token
    overlap); ``content_hash`` is the dedup key — the normalized title +
    summary digest, unique per topic.

    Attributes:
        id: Primary key.
        topic_id: Owning topic; rows cascade on topic delete.
        title: Result title as summarized.
        summary: One-line summary of the result.
        source: Hostname of the result link.
        link: The result URL.
        relevance: Relevance score assigned at run time (0..1).
        content_hash: Dedup digest of title + summary.
        created_at: Row creation timestamp (UTC).
    """

    __tablename__ = "topic_summary"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topic.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    link: Mapped[str] = mapped_column(String, nullable=False)
    relevance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    content_hash: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    topic: Mapped["Topic"] = relationship(back_populates="summaries")
