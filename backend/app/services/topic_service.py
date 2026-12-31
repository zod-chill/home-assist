"""Topic-search business logic: CRUD, the run pipeline, and the scheduler.

Owns the whole topic pipeline: search the provider for the topic's query,
score each result for relevance against the query, summarize it through
the LLM (falling back to the provider snippet), dedup against the topic's
stored summaries by content hash and token similarity, and persist the
survivors. The tolerance profile (``app.services.tolerance``) decides how
much noise each topic accepts.

The scheduler half claims due topics atomically (conditional UPDATE that
flips ``next_run_at`` forward), so two workers polling at the same time
never run the same topic twice. Routes and MCP tools stay thin and
delegate here.
"""

import hashlib
import json
import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.topic import Topic, TopicSummary, TopicTolerance
from app.schemas.topics import TopicRead, TopicRunResult, TopicSummaryRead
from app.services.search import SearchProvider, get_search_provider
from app.services.tolerance import get_profile

logger = logging.getLogger(__name__)

LLM_TIMEOUT_SECONDS = 15.0
SUMMARY_MAX_CHARS = 500
SUMMARIES_DEFAULT_LIMIT = 100
SUMMARIES_MAX_LIMIT = 500
CLAIM_BATCH_SIZE = 50

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_SUMMARY_SYSTEM_PROMPT = (
    "You summarize one web-search result for a news dashboard. Respond with "
    "STRICT JSON only — no prose, no markdown, no code fences. The JSON must "
    'match exactly this shape: {"title": "string", "summary": "string"}\n'
    "Constraints:\n"
    "- title: a clean, concise headline (max 120 characters).\n"
    "- summary: one or two sentences (max 400 characters) stating what "
    "happened and why it matters; no hedging, no 'this article discusses'.\n"
    "Use only the information in the given title and snippet."
)


class TopicServiceError(Exception):
    """Base class for topic service errors.

    Carries the HTTP status code, error code, message, and details used to
    build the standard ``{code, message, details}`` error body.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class TopicNotFoundError(TopicServiceError):
    """Raised when a topic id does not exist (404)."""

    def __init__(self, topic_id: str):
        super().__init__(404, "not-found", f"topic not found: {topic_id}", {"topic_id": topic_id})


class TopicNameTakenError(TopicServiceError):
    """Raised when a topic name is already used by another topic (409)."""

    def __init__(self, name: str):
        super().__init__(409, "conflict", f"topic name already taken: {name}", {"name": name})


def _tokens(text: str) -> set[str]:
    """Return the lowercased alphanumeric word tokens of ``text``."""
    return set(_TOKEN_RE.findall(text.lower()))


def _jaccard(left: set[str], right: set[str]) -> float:
    """Return the Jaccard similarity of two token sets (0.0 when both empty)."""
    if not left and not right:
        return 0.0
    union = left | right
    return len(left & right) / len(union)


def relevance_score(query: str, title: str, snippet: str) -> float:
    """Score how much of the query's vocabulary the result covers.

    Args:
        query: The topic's search query.
        title: The result title.
        snippet: The result snippet.

    Returns:
        The fraction of query tokens present in the result's title+snippet,
        in 0..1. An empty query scores 1.0 (everything is relevant).
    """
    query_tokens = _tokens(query)
    if not query_tokens:
        return 1.0
    result_tokens = _tokens(f"{title} {snippet}")
    return len(query_tokens & result_tokens) / len(query_tokens)


def content_hash(title: str, summary: str) -> str:
    """Return the dedup digest of a normalized title + summary pair.

    Normalization lowercases and collapses whitespace so cosmetic
    differences do not defeat the unique constraint.

    Args:
        title: The result title.
        summary: The result summary.

    Returns:
        A SHA-256 hex digest.
    """
    normalized = " ".join(f"{title} {summary}".lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def summarize_result(title: str, snippet: str, settings: Settings) -> tuple[str, str]:
    """Summarize one search result through the LLM, falling back to the snippet.

    POSTs to ``{llm_url}/chat/completions`` asking for strict JSON
    ``{"title", "summary"}``. Any failure (transport, malformed JSON,
    missing fields) falls back to the original title and the provider
    snippet, so a flaky LLM never drops a result.

    Args:
        title: The provider's result title.
        snippet: The provider's result snippet.
        settings: Application settings providing ``llm_url`` and ``llm_model``.

    Returns:
        The ``(title, summary)`` pair to store.
    """
    payload = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": f"Title: {title}\nSnippet: {snippet}"},
        ],
    }
    url = f"{settings.llm_url.rstrip('/')}/chat/completions"
    try:
        with httpx.Client(timeout=LLM_TIMEOUT_SECONDS) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        text = str(content).strip()
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        data = json.loads(text.strip())
        summary = str(data["summary"]).strip()[:SUMMARY_MAX_CHARS]
        clean_title = str(data["title"]).strip()[:120] or title
        if summary:
            return clean_title, summary
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("topic summarization failed for %r: %s", title, exc)
    return title, (snippet or title)[:SUMMARY_MAX_CHARS]


# --- CRUD ---------------------------------------------------------------------


def create_topic(
    db: Session,
    *,
    name: str,
    query: str,
    tolerance: TopicTolerance = TopicTolerance.MODERATE,
    interval_hours: int = 3,
    enabled: bool = True,
) -> TopicRead:
    """Create a topic and schedule its first run.

    An enabled topic is due immediately (``next_run_at`` = now); a
    disabled topic waits until it is enabled.

    Args:
        db: The database session.
        name: Unique display name.
        query: The search query text.
        tolerance: Noise-tolerance profile (default ``moderate``).
        interval_hours: Schedule cadence in hours.
        enabled: Whether the scheduler runs this topic.

    Returns:
        The created topic as :class:`TopicRead`.

    Raises:
        TopicNameTakenError: If another topic already uses ``name`` (409).
    """
    topic = Topic(
        name=name,
        query=query,
        tolerance=tolerance,
        interval_hours=interval_hours,
        enabled=enabled,
        next_run_at=datetime.now(UTC) if enabled else None,
    )
    db.add(topic)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise TopicNameTakenError(name) from exc
    db.refresh(topic)
    return _to_topic_read(topic)


def list_topics(db: Session) -> list[TopicRead]:
    """List all topics, newest first.

    Args:
        db: The database session.

    Returns:
        All topics ordered by ``created_at`` descending.
    """
    topics = db.scalars(select(Topic).order_by(Topic.created_at.desc())).all()
    return [_to_topic_read(t) for t in topics]


def get_topic(db: Session, topic_id: str) -> TopicRead:
    """Fetch one topic by id.

    Args:
        db: The database session.
        topic_id: The topic UUID as a string.

    Returns:
        The topic as :class:`TopicRead`.

    Raises:
        TopicNotFoundError: If no topic has that id (404).
    """
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)
    return _to_topic_read(topic)


def update_topic(db: Session, topic_id: str, changes: dict[str, Any]) -> TopicRead:
    """Partially update a topic; only present fields change.

    Flipping ``enabled`` reschedules: enabling a topic with no
    ``next_run_at`` makes it due immediately; disabling clears
    ``next_run_at`` so the scheduler skips it.

    Args:
        db: The database session.
        topic_id: The topic UUID as a string.
        changes: Fields to apply (``name``, ``query``, ``tolerance``,
            ``interval_hours``, ``enabled``).

    Returns:
        The updated topic as :class:`TopicRead`.

    Raises:
        TopicNotFoundError: If no topic has that id (404).
        TopicNameTakenError: If the new name collides with another topic.
    """
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)
    for field in ("name", "query", "tolerance", "interval_hours", "enabled"):
        if field in changes and changes[field] is not None:
            setattr(topic, field, changes[field])
    if "enabled" in changes and changes["enabled"] is not None:
        if changes["enabled"] and topic.next_run_at is None:
            topic.next_run_at = datetime.now(UTC)
        elif not changes["enabled"]:
            topic.next_run_at = None
    new_name = changes.get("name")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise TopicNameTakenError(str(new_name)) from exc
    db.refresh(topic)
    return _to_topic_read(topic)


def delete_topic(db: Session, topic_id: str) -> None:
    """Delete a topic; its summaries cascade.

    Args:
        db: The database session.
        topic_id: The topic UUID as a string.

    Raises:
        TopicNotFoundError: If no topic has that id (404).
    """
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)
    db.delete(topic)
    db.commit()


def get_topic_orm(db: Session, topic_id: str) -> Topic:
    """Fetch one topic as an ORM object.

    Args:
        db: The database session.
        topic_id: The topic UUID as a string.

    Returns:
        The attached ``Topic`` ORM object.

    Raises:
        TopicNotFoundError: If no topic has that id (404).
    """
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)
    return topic


def list_topic_summaries(
    db: Session, topic_id: str, limit: int = SUMMARIES_DEFAULT_LIMIT
) -> list[TopicSummaryRead]:
    """List a topic's stored summaries, newest first.

    Args:
        db: The database session.
        topic_id: The topic UUID as a string.
        limit: Maximum rows to return (capped at 500).

    Returns:
        The topic's summaries ordered by ``created_at`` descending.

    Raises:
        TopicNotFoundError: If no topic has that id (404).
    """
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)
    limit = max(1, min(limit, SUMMARIES_MAX_LIMIT))
    rows = db.scalars(
        select(TopicSummary)
        .where(TopicSummary.topic_id == topic.id)
        .order_by(TopicSummary.created_at.desc())
        .limit(limit)
    ).all()
    return [_to_summary_read(s) for s in rows]


# --- Run pipeline ---------------------------------------------------------------


def run_topic(
    db: Session,
    topic: Topic,
    provider: SearchProvider | None = None,
    summarizer: Callable[[str, str], tuple[str, str]] | None = None,
) -> TopicRunResult:
    """Run one topic end to end: search, filter, summarize, dedup, store.

    The tolerance profile decides the provider cap, the relevance bar, and
    the duplicate-similarity threshold. Results are deduped against the
    topic's stored summaries (content hash, then Jaccard similarity over
    title+summary tokens) and against earlier results of the same run.
    The topic's ``last_run_at`` and ``next_run_at`` are always updated.

    Args:
        db: The database session.
        topic: The topic to run (must be attached to ``db``).
        provider: Search provider; defaults to the configured one.
        summarizer: ``(title, snippet) -> (title, summary)``; defaults to
            the LLM summarizer.

    Returns:
        The run outcome counts as :class:`TopicRunResult`.
    """
    profile = get_profile(topic.tolerance)
    search = provider if provider is not None else get_search_provider()
    summarize = summarizer if summarizer is not None else _default_summarizer
    now = datetime.now(UTC)

    results = search.search(topic.query, profile.max_results)
    existing = db.scalars(select(TopicSummary).where(TopicSummary.topic_id == topic.id)).all()
    seen_hashes = {s.content_hash for s in existing}
    seen_tokens = [_tokens(f"{s.title} {s.summary}") for s in existing]

    stored = 0
    duplicates = 0
    filtered = 0
    for result in results:
        score = relevance_score(topic.query, result.title, result.snippet)
        if score < profile.min_relevance:
            filtered += 1
            continue
        title, summary = summarize(result.title, result.snippet)
        digest = content_hash(title, summary)
        tokens = _tokens(f"{title} {summary}")
        if digest in seen_hashes or any(
            _jaccard(tokens, known) >= profile.duplicate_similarity for known in seen_tokens
        ):
            duplicates += 1
            continue
        db.add(
            TopicSummary(
                topic_id=topic.id,
                title=title,
                summary=summary,
                source=result.source,
                link=result.link,
                relevance=round(score, 4),
                content_hash=digest,
            )
        )
        seen_hashes.add(digest)
        seen_tokens.append(tokens)
        stored += 1

    topic.last_run_at = now
    topic.next_run_at = now + timedelta(hours=topic.interval_hours)
    db.commit()
    logger.info(
        "topic %s ran: searched=%d stored=%d duplicates=%d filtered=%d",
        topic.id,
        len(results),
        stored,
        duplicates,
        filtered,
    )
    return TopicRunResult(
        topic_id=topic.id,
        searched=len(results),
        stored=stored,
        duplicates=duplicates,
        filtered=filtered,
    )


def _default_summarizer(title: str, snippet: str) -> tuple[str, str]:
    """Summarize via the LLM using the current application settings."""
    return summarize_result(title, snippet, get_settings())


def claim_due_topics(session: Session, now: datetime, limit: int = CLAIM_BATCH_SIZE) -> list[Any]:
    """Atomically claim up to ``limit`` due topics for this worker.

    The claim is an optimistic conditional UPDATE: due enabled topics have
    ``next_run_at`` flipped forward by their own interval and
    ``last_run_at`` stamped, and the ``returning`` ids are the topics this
    worker owns. A concurrent worker's identical claim matches no due rows,
    so it claims nothing.

    Args:
        session: Database session for the operation.
        now: The reference time; topics with ``next_run_at <= now`` are due.
        limit: Maximum topics to claim per tick (default 50).

    Returns:
        The claimed topics as ORM objects, in claim order.
    """
    batch_ids = (
        session.execute(
            select(Topic.id)
            .where(
                Topic.enabled.is_(True),
                Topic.next_run_at.is_not(None),
                Topic.next_run_at <= now,
            )
            .order_by(Topic.next_run_at)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    if not batch_ids:
        return []
    claimed = (
        session.execute(
            update(Topic)
            .where(
                Topic.id.in_(batch_ids),
                Topic.enabled.is_(True),
                Topic.next_run_at <= now,
            )
            .values(
                next_run_at=now + func.make_interval(0, 0, 0, 0, Topic.interval_hours),
                last_run_at=now,
            )
            .returning(Topic)
        )
        .scalars()
        .all()
    )
    session.commit()
    if len(claimed) < len(batch_ids):
        logger.warning(
            "topic claim conflict: claimed %d of %d due topic(s); a concurrent worker won the rest",
            len(claimed),
            len(batch_ids),
        )
    return list(claimed)


def process_due_topics(
    session: Session,
    provider: SearchProvider | None = None,
    summarizer: Callable[[str, str], tuple[str, str]] | None = None,
) -> int:
    """Claim the due topic batch and run every claimed topic.

    This is the scheduler's full work of one poll tick. A topic whose run
    raises is logged and skipped; its ``next_run_at`` was already moved
    forward by the claim, so it retries after one interval rather than
    hot-looping on a persistent failure.

    Args:
        session: Database session for the operation.
        provider: Search provider; defaults to the configured one.
        summarizer: ``(title, snippet) -> (title, summary)``; defaults to
            the LLM summarizer.

    Returns:
        The number of topics claimed and run.
    """
    claimed = claim_due_topics(session, datetime.now(UTC))
    logger.info("topic tick: %d due topic(s) claimed", len(claimed))
    for topic in claimed:
        try:
            run_topic(session, topic, provider=provider, summarizer=summarizer)
        except Exception:
            logger.exception("topic %s run failed; will retry next interval", topic.id)
    return len(claimed)


# --- Read-schema conversion ------------------------------------------------------


def _to_topic_read(topic: Topic) -> TopicRead:
    """Convert a Topic ORM object to its read schema."""
    return TopicRead.model_validate(topic)


def _to_summary_read(summary: TopicSummary) -> TopicSummaryRead:
    """Convert a TopicSummary ORM object to its read schema."""
    return TopicSummaryRead.model_validate(summary)
