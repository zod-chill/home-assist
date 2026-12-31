"""Tests for the topic-search feature: CRUD, the run pipeline, and the scheduler.

CRUD tests drive the HTTP layer through an ``api_client`` bound to the
per-test rolled-back ``db_session``. Run-pipeline tests inject a fake
search provider and a fake summarizer (or mock ``httpx`` for the LLM
call) against the real database. Scheduler tests exercise
``claim_due_topics`` / ``process_due_topics`` directly.
"""

import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models.topic import Topic, TopicSummary, TopicTolerance
from app.services.search import SearchResult
from app.services.topic_service import (
    claim_due_topics,
    create_topic,
    get_topic_orm,
    process_due_topics,
    run_topic,
    summarize_result,
)

_RESULT_FULL = SearchResult(
    title="Heavy rain forecast for the bay area",
    snippet="Rain all day tomorrow.",
    link="https://example.com/rain",
    source="example.com",
)
_RESULT_PARTIAL = SearchResult(
    title="Bay area surf report",
    snippet="Waves at the bay tonight.",
    link="https://example.com/surf",
    source="example.com",
)
_RESULT_WEAK = SearchResult(
    title="Surf conditions at the bay",
    snippet="Waves tonight.",
    link="https://example.com/weak",
    source="example.com",
)
_RESULT_VARIANT = SearchResult(
    title="  HEAVY RAIN FORECAST FOR THE BAY AREA ",
    snippet="rain all day tomorrow.",
    link="https://example.com/rain-variant",
    source="example.com",
)
_JACCARD_A = SearchResult(
    title="Heavy rain forecast bay area tonight",
    snippet="Storm warnings issued.",
    link="https://example.com/a",
    source="example.com",
)
_JACCARD_B = SearchResult(
    title="Heavy rain forecast bay region tomorrow",
    snippet="Storm warnings issued.",
    link="https://example.com/b",
    source="example.com",
)


class FakeProvider:
    """A search provider returning fixed results and recording its calls."""

    name = "fake"

    def __init__(self, results: list[SearchResult]) -> None:
        self.results = results
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, limit: int) -> list[SearchResult]:
        """Record the call and return up to ``limit`` results."""
        self.calls.append((query, limit))
        return self.results[:limit]


class BoomProvider:
    """A search provider whose search always fails."""

    name = "boom"

    def search(self, query: str, limit: int) -> list[SearchResult]:
        """Raise unconditionally."""
        raise RuntimeError("provider down")


def _identity(title: str, snippet: str) -> tuple[str, str]:
    """A summarizer that keeps the provider's title and snippet."""
    return title, snippet


def _mock_llm_client(contents: list[str]) -> MagicMock:
    """Build a mocked ``httpx.Client`` serving the given LLM responses."""
    client = MagicMock()
    client.__enter__.return_value = client  # the service uses ``with httpx.Client(...)``
    client.post.side_effect = [
        httpx.Response(
            200,
            json={"choices": [{"message": {"content": c}}]},
            request=httpx.Request("POST", "http://llm.test/chat/completions"),
        )
        for c in contents
    ]
    return client


@pytest.fixture()
def api_client(app, db_session):
    """Provide a TestClient whose ``get_db`` dependency is ``db_session``."""

    def _override_get_db() -> Session:
        return db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


def _create_topic(api_client, **overrides):
    """Create a topic via the API and return the parsed response body."""
    payload = {"name": "Local weather", "query": "weather alert San Mateo"}
    payload.update(overrides)
    response = api_client.post("/api/v1/topics", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _make_topic(
    session: Session,
    *,
    name: str,
    query: str = "rain forecast bay area",
    tolerance: TopicTolerance = TopicTolerance.MODERATE,
    interval_hours: int = 3,
    enabled: bool = True,
    next_run_at: datetime | None = None,
    created_at: datetime | None = None,
) -> Topic:
    """Insert a topic row and return it."""
    topic = Topic(
        name=name,
        query=query,
        tolerance=tolerance,
        interval_hours=interval_hours,
        enabled=enabled,
        next_run_at=next_run_at,
        created_at=created_at or datetime.now(UTC),
    )
    session.add(topic)
    session.flush()
    return topic


# --- CRUD -----------------------------------------------------------------------


def test_create_topic_returns_201_with_schedule(api_client):
    body = _create_topic(api_client, name="Local weather", query="weather alert San Mateo")
    assert body["name"] == "Local weather"
    assert body["query"] == "weather alert San Mateo"
    assert body["tolerance"] == "moderate"
    assert body["interval_hours"] == 3
    assert body["enabled"] is True
    assert body["last_run_at"] is None
    assert body["next_run_at"] is not None
    next_run = datetime.fromisoformat(body["next_run_at"])
    assert next_run >= datetime.now(UTC) - timedelta(minutes=1)


def test_create_topic_disabled_has_no_schedule(api_client):
    body = _create_topic(api_client, name="Paused topic", query="snow report", enabled=False)
    assert body["enabled"] is False
    assert body["next_run_at"] is None


def test_create_topic_duplicate_name_returns_409(api_client):
    _create_topic(api_client, name="Local weather", query="weather alert")
    response = api_client.post(
        "/api/v1/topics", json={"name": "Local weather", "query": "something else"}
    )
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "conflict"
    assert body["details"] == {"name": "Local weather"}


def test_list_topics_returns_topics_newest_first(api_client, db_session):
    _make_topic(db_session, name="Older", created_at=datetime.now(UTC) - timedelta(hours=2))
    _make_topic(db_session, name="Newer", created_at=datetime.now(UTC))
    body = api_client.get("/api/v1/topics").json()
    assert [topic["name"] for topic in body] == ["Newer", "Older"]


def test_get_topic_returns_the_topic(api_client):
    created = _create_topic(api_client)
    body = api_client.get(f"/api/v1/topics/{created['id']}").json()
    assert body == created


def test_get_unknown_topic_returns_404(api_client):
    missing = str(uuid.uuid4())
    response = api_client.get(f"/api/v1/topics/{missing}")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not-found"
    assert body["details"] == {"topic_id": missing}


def test_patch_topic_updates_only_given_fields(api_client):
    created = _create_topic(api_client, name="Rain topic", query="rain forecast")
    body = api_client.patch(
        f"/api/v1/topics/{created['id']}", json={"query": "snow forecast", "tolerance": "high"}
    ).json()
    assert body["query"] == "snow forecast"
    assert body["tolerance"] == "high"
    assert body["name"] == "Rain topic"
    assert body["interval_hours"] == 3
    assert body["enabled"] is True


def test_patch_rename_onto_existing_name_returns_409(api_client):
    _create_topic(api_client, name="First", query="one")
    second = _create_topic(api_client, name="Second", query="two")
    response = api_client.patch(f"/api/v1/topics/{second['id']}", json={"name": "First"})
    assert response.status_code == 409
    assert response.json()["details"] == {"name": "First"}


def test_patch_unknown_topic_returns_404(api_client):
    response = api_client.patch(f"/api/v1/topics/{uuid.uuid4()}", json={"name": "Ghost"})
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_patch_enable_makes_topic_due_and_disable_clears_schedule(api_client):
    created = _create_topic(api_client, name="Paused topic", query="snow", enabled=False)
    assert created["next_run_at"] is None
    enabled = api_client.patch(f"/api/v1/topics/{created['id']}", json={"enabled": True}).json()
    assert enabled["enabled"] is True
    assert enabled["next_run_at"] is not None
    disabled = api_client.patch(f"/api/v1/topics/{created['id']}", json={"enabled": False}).json()
    assert disabled["enabled"] is False
    assert disabled["next_run_at"] is None


def test_delete_topic_returns_204_and_cascades_summaries(api_client, db_session):
    created = _create_topic(api_client)
    topic_id = uuid.UUID(created["id"])
    for index in range(2):
        db_session.add(
            TopicSummary(
                topic_id=topic_id,
                title=f"Summary {index}",
                summary="Stored result.",
                source="example.com",
                link=f"https://example.com/{index}",
                relevance=0.5,
                content_hash=f"hash-{index}",
            )
        )
    db_session.flush()
    response = api_client.delete(f"/api/v1/topics/{created['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert db_session.scalar(select(func.count()).select_from(TopicSummary)) == 0
    assert api_client.get(f"/api/v1/topics/{created['id']}").status_code == 404


def test_delete_unknown_topic_returns_404(api_client):
    response = api_client.delete(f"/api/v1/topics/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_list_topic_summaries_returns_newest_first_with_limit(api_client, db_session):
    created = _create_topic(api_client, name="Rain topic")
    topic_id = uuid.UUID(created["id"])
    now = datetime.now(UTC)
    db_session.add(
        TopicSummary(
            topic_id=topic_id,
            title="Older",
            summary="Old result.",
            source="example.com",
            link="https://example.com/old",
            relevance=0.4,
            content_hash="old",
            created_at=now - timedelta(hours=1),
        )
    )
    db_session.add(
        TopicSummary(
            topic_id=topic_id,
            title="Newer",
            summary="New result.",
            source="example.com",
            link="https://example.com/new",
            relevance=0.9,
            content_hash="new",
            created_at=now,
        )
    )
    db_session.flush()
    body = api_client.get(f"/api/v1/topics/{created['id']}/summaries").json()
    assert [summary["title"] for summary in body] == ["Newer", "Older"]
    assert body[0]["relevance"] == 0.9
    limited = api_client.get(
        f"/api/v1/topics/{created['id']}/summaries", params={"limit": 1}
    ).json()
    assert [summary["title"] for summary in limited] == ["Newer"]
    assert api_client.get(f"/api/v1/topics/{uuid.uuid4()}/summaries").status_code == 404


# --- Run pipeline ---------------------------------------------------------------


def test_run_topic_stores_results_and_reschedules(db_session):
    topic = create_topic(
        db_session, name="Rain topic", query="rain forecast bay area", interval_hours=6
    )
    orm = get_topic_orm(db_session, str(topic.id))
    provider = FakeProvider([_RESULT_FULL, _RESULT_PARTIAL])
    result = run_topic(db_session, orm, provider=provider, summarizer=_identity)
    assert result.topic_id == orm.id
    assert result.searched == 2
    assert result.stored == 2
    assert result.duplicates == 0
    assert result.filtered == 0
    assert provider.calls == [("rain forecast bay area", 8)]
    rows = db_session.scalars(select(TopicSummary).where(TopicSummary.topic_id == orm.id)).all()
    assert {row.relevance for row in rows} == {1.0, 0.5}
    assert {row.link for row in rows} == {"https://example.com/rain", "https://example.com/surf"}
    db_session.refresh(orm)
    assert orm.last_run_at is not None
    assert orm.next_run_at >= datetime.now(UTC) + timedelta(hours=6) - timedelta(seconds=5)


def test_run_topic_dedupes_identical_results_on_second_run(db_session):
    topic = create_topic(db_session, name="Rain topic", query="rain forecast bay area")
    orm = get_topic_orm(db_session, str(topic.id))
    provider = FakeProvider([_RESULT_FULL, _RESULT_VARIANT])
    first = run_topic(db_session, orm, provider=provider, summarizer=_identity)
    assert first.stored == 1
    assert first.duplicates == 1  # case/whitespace variant hashes onto the stored row
    second = run_topic(db_session, orm, provider=provider, summarizer=_identity)
    assert second.searched == 2
    assert second.stored == 0
    assert second.duplicates == 2
    assert (
        len(db_session.scalars(select(TopicSummary).where(TopicSummary.topic_id == orm.id)).all())
        == 1
    )


def test_run_topic_jaccard_dedup_threshold_differs_by_tolerance(db_session):
    low = create_topic(
        db_session, name="Low", query="rain forecast bay area", tolerance=TopicTolerance.LOW
    )
    moderate = create_topic(db_session, name="Moderate", query="rain forecast bay area")
    provider = FakeProvider([_JACCARD_A, _JACCARD_B])
    low_run = run_topic(
        db_session, get_topic_orm(db_session, str(low.id)), provider=provider, summarizer=_identity
    )
    assert low_run.stored == 1
    assert low_run.duplicates == 1  # Jaccard ~0.64 >= low's 0.60 bar
    mod_run = run_topic(
        db_session,
        get_topic_orm(db_session, str(moderate.id)),
        provider=provider,
        summarizer=_identity,
    )
    assert mod_run.stored == 2
    assert mod_run.duplicates == 0  # ~0.64 is below moderate's 0.75 bar


def test_run_topic_relevance_threshold_differs_by_tolerance(db_session):
    low = create_topic(
        db_session, name="Low", query="rain forecast bay area", tolerance=TopicTolerance.LOW
    )
    high = create_topic(
        db_session, name="High", query="rain forecast bay area", tolerance=TopicTolerance.HIGH
    )
    provider = FakeProvider([_RESULT_FULL, _RESULT_WEAK])
    low_run = run_topic(
        db_session, get_topic_orm(db_session, str(low.id)), provider=provider, summarizer=_identity
    )
    assert low_run.stored == 1
    assert low_run.filtered == 1  # 0.25 overlap is below low's 0.45 bar
    high_run = run_topic(
        db_session, get_topic_orm(db_session, str(high.id)), provider=provider, summarizer=_identity
    )
    assert high_run.stored == 2
    assert high_run.filtered == 0  # 0.25 clears high's 0.15 bar


def test_run_topic_provider_failure_raises_without_storing(db_session):
    topic = create_topic(db_session, name="Rain topic", query="rain forecast bay area")
    orm = get_topic_orm(db_session, str(topic.id))
    with pytest.raises(RuntimeError):
        run_topic(db_session, orm, provider=BoomProvider(), summarizer=_identity)
    assert (
        db_session.scalars(select(TopicSummary).where(TopicSummary.topic_id == orm.id)).all() == []
    )
    db_session.refresh(orm)
    assert orm.last_run_at is None
    assert orm.next_run_at is not None  # the failed run left the schedule untouched


def test_summarize_result_uses_llm_json():
    settings = get_settings()
    client = _mock_llm_client([json.dumps({"title": "Clean headline", "summary": "LLM summary."})])
    with patch("app.services.topic_service.httpx.Client", return_value=client):
        title, summary = summarize_result("Raw title", "Raw snippet", settings)
    assert (title, summary) == ("Clean headline", "LLM summary.")
    assert client.post.call_args.args[0] == f"{settings.llm_url.rstrip('/')}/chat/completions"
    payload = client.post.call_args.kwargs["json"]
    assert payload["model"] == settings.llm_model
    assert payload["temperature"] == 0


def test_summarize_result_falls_back_on_malformed_response():
    settings = get_settings()
    client = _mock_llm_client(["not json at all"])
    with patch("app.services.topic_service.httpx.Client", return_value=client):
        title, summary = summarize_result("Raw title", "Raw snippet", settings)
    assert (title, summary) == ("Raw title", "Raw snippet")


def test_run_endpoint_returns_outcome_counts_and_pushes_schedule(api_client):
    topic_id = _create_topic(
        api_client, name="Rain topic", query="rain forecast bay area", interval_hours=4
    )["id"]
    provider = FakeProvider([_RESULT_FULL, _RESULT_PARTIAL])
    llm = _mock_llm_client(
        [
            json.dumps({"title": "Heavy rain forecast", "summary": "Rain all day tomorrow."}),
            json.dumps({"title": "Bay area surf report", "summary": "Waves at the bay."}),
        ]
    )
    with (
        patch("app.services.topic_service.get_search_provider", return_value=provider),
        patch("app.services.topic_service.httpx.Client", return_value=llm),
    ):
        response = api_client.post(f"/api/v1/topics/{topic_id}/run")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "topic_id": topic_id,
        "searched": 2,
        "stored": 2,
        "duplicates": 0,
        "filtered": 0,
    }
    assert provider.calls == [("rain forecast bay area", 8)]
    assert (
        llm.post.call_args_list[0].args[0]
        == f"{get_settings().llm_url.rstrip('/')}/chat/completions"
    )
    body = api_client.get(f"/api/v1/topics/{topic_id}").json()
    assert body["last_run_at"] is not None
    next_run = datetime.fromisoformat(body["next_run_at"])
    assert next_run >= datetime.now(UTC) + timedelta(hours=4) - timedelta(seconds=30)


def test_run_endpoint_unknown_topic_returns_404(api_client):
    missing = str(uuid.uuid4())
    response = api_client.post(f"/api/v1/topics/{missing}/run")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not-found"
    assert body["details"] == {"topic_id": missing}


# --- Scheduler -------------------------------------------------------------------


def test_claim_due_topics_claims_only_due_enabled_topics_and_flips_schedule(db_session):
    now = datetime.now(UTC)
    due = _make_topic(
        db_session, name="Due", next_run_at=now - timedelta(minutes=5), interval_hours=2
    )
    future = _make_topic(db_session, name="Future", next_run_at=now + timedelta(hours=1))
    disabled = _make_topic(
        db_session, name="Disabled", enabled=False, next_run_at=now - timedelta(hours=1)
    )
    claimed = claim_due_topics(db_session, now)
    assert [topic.name for topic in claimed] == ["Due"]
    db_session.refresh(due)
    assert due.last_run_at == now
    assert due.next_run_at == now + timedelta(hours=2)
    db_session.refresh(future)
    assert future.next_run_at == now + timedelta(hours=1)  # untouched
    db_session.refresh(disabled)
    assert disabled.next_run_at == now - timedelta(hours=1)  # untouched


def test_claim_due_topics_second_claim_is_empty(db_session):
    now = datetime.now(UTC)
    _make_topic(db_session, name="Due", next_run_at=now - timedelta(minutes=1), interval_hours=3)
    assert len(claim_due_topics(db_session, now)) == 1
    assert claim_due_topics(db_session, now) == []  # schedule already flipped forward


def test_claim_due_topics_respects_limit_oldest_first(db_session):
    now = datetime.now(UTC)
    for index in range(3):
        _make_topic(db_session, name=f"Due {index}", next_run_at=now - timedelta(minutes=index + 1))
    claimed = claim_due_topics(db_session, now, limit=2)
    # The two oldest topics are claimed; UPDATE...RETURNING does not
    # guarantee row order, so compare as a set.
    assert {topic.name for topic in claimed} == {"Due 2", "Due 1"}


def test_process_due_topics_runs_claimed_topics_and_returns_count(db_session):
    now = datetime.now(UTC)
    first = _make_topic(
        db_session,
        name="First",
        query="rain forecast bay area",
        next_run_at=now - timedelta(minutes=5),
    )
    second = _make_topic(
        db_session,
        name="Second",
        query="heavy rain bay area",
        next_run_at=now - timedelta(minutes=4),
    )
    provider = FakeProvider([_RESULT_FULL])
    count = process_due_topics(db_session, provider=provider, summarizer=_identity)
    assert count == 2
    assert provider.calls == [("rain forecast bay area", 8), ("heavy rain bay area", 8)]
    rows = db_session.scalars(select(TopicSummary)).all()
    assert {row.topic_id for row in rows} == {first.id, second.id}
    db_session.refresh(first)
    assert first.last_run_at is not None
    assert first.next_run_at >= now + timedelta(hours=3) - timedelta(seconds=5)


def test_process_due_topics_skips_disabled_and_future_topics(db_session):
    now = datetime.now(UTC)
    _make_topic(db_session, name="Disabled", enabled=False, next_run_at=now - timedelta(hours=1))
    _make_topic(db_session, name="Future", next_run_at=now + timedelta(hours=1))
    assert process_due_topics(db_session, provider=FakeProvider([]), summarizer=_identity) == 0


def test_process_due_topics_provider_failure_keeps_claim_and_runs_others(db_session):
    now = datetime.now(UTC)
    broken = _make_topic(
        db_session,
        name="Broken",
        query="fail query",
        next_run_at=now - timedelta(minutes=5),
        interval_hours=4,
    )
    healthy = _make_topic(
        db_session,
        name="Healthy",
        query="rain forecast bay area",
        next_run_at=now - timedelta(minutes=4),
    )

    class FlakyProvider:
        """Raises for one query, delegates the rest to a fake provider."""

        name = "flaky"

        def search(self, query: str, limit: int) -> list[SearchResult]:
            if query == "fail query":
                raise RuntimeError("provider down")
            return FakeProvider([_RESULT_FULL]).search(query, limit)

    count = process_due_topics(db_session, provider=FlakyProvider(), summarizer=_identity)
    assert count == 2  # the failed topic was still claimed and counted
    db_session.refresh(broken)
    assert broken.last_run_at is not None  # stamped by the claim
    assert broken.next_run_at >= now + timedelta(hours=4) - timedelta(seconds=5)  # claim kept
    rows = db_session.scalars(select(TopicSummary)).all()
    assert [row.topic_id for row in rows] == [healthy.id]
