"""Pydantic schemas for the topic-search endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.topic import TopicTolerance


class TopicCreate(BaseModel):
    """Request body for ``POST /topics``."""

    name: str = Field(min_length=1, max_length=200, description="Unique display name.")
    query: str = Field(min_length=1, max_length=500, description="Search query text.")
    tolerance: TopicTolerance = Field(
        default=TopicTolerance.MODERATE,
        description="Noise-tolerance profile; ``moderate`` is the default.",
    )
    interval_hours: int = Field(default=3, ge=1, le=720, description="Schedule cadence in hours.")
    enabled: bool = Field(default=True, description="Whether the scheduler runs this topic.")


class TopicUpdate(BaseModel):
    """Request body for ``PATCH /topics/{id}``; only present fields change."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    query: str | None = Field(default=None, min_length=1, max_length=500)
    tolerance: TopicTolerance | None = None
    interval_hours: int | None = Field(default=None, ge=1, le=720)
    enabled: bool | None = None


class TopicRead(BaseModel):
    """A topic as returned by the API."""

    id: UUID
    name: str
    query: str
    tolerance: TopicTolerance
    interval_hours: int
    enabled: bool
    next_run_at: datetime | None
    last_run_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TopicSummaryRead(BaseModel):
    """One stored topic summary as returned by the API."""

    id: UUID
    topic_id: UUID
    title: str
    summary: str
    source: str
    link: str
    relevance: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TopicRunResult(BaseModel):
    """Outcome of one topic run (scheduled or manual)."""

    topic_id: UUID
    searched: int = Field(description="Results the provider returned.")
    stored: int = Field(description="New summaries persisted.")
    duplicates: int = Field(description="Results dropped as duplicates.")
    filtered: int = Field(description="Results dropped below the relevance bar.")
