"""In-process tests for the FastMCP server (``home_assist_mcp.server``).

The MCP tools are thin wrappers over the service layer, so these tests drive
them in-process through ``FastMCP.call_tool`` against the same per-test
rolled-back database the backend tests use. ``call_tool`` returns
``(content, structured)`` tuples; list-returning tools wrap their items under
a ``"result"`` key.
"""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from app.models.calendar_event import (
    CalendarEvent,
    CalendarEventKind,
    CalendarEventStatus,
)
from app.models.person import Person
from app.services import topic_service
from app.services.notifications import NotFoundError
from app.services.notifications import ValidationError as ServiceValidationError
from app.services.search import SearchResult
from app.services.topic_service import TopicNameTakenError, TopicNotFoundError
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.engine import Connection, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from home_assist_mcp.server import create_server


@pytest.fixture()
def mcp_session(
    migrated_test_database: None,
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Session]:
    """Yield a per-test rolled-back session and bind the MCP service to it.

    ``home_assist_mcp.db.SessionLocal`` is patched to a sessionmaker on the
    same connection, so the tools read and write inside the test transaction
    through ``session_scope``.
    """
    engine: Engine = create_engine(test_database_url)
    connection: Connection = engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection)
    monkeypatch.setattr("home_assist_mcp.db.SessionLocal", session_factory)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture()
def server(mcp_session: Session) -> FastMCP:
    """Build a fresh MCP server bound to the test session."""
    return create_server()


def _call_tool(server: FastMCP, name: str, arguments: dict[str, Any] | None = None) -> Any:
    """Call an MCP tool in-process and return its structured result."""
    result = asyncio.run(server.call_tool(name, arguments or {}))
    assert isinstance(result, tuple)
    return result[1]


def _call_list_tool(
    server: FastMCP, name: str, arguments: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Call a list-returning MCP tool and unwrap the ``"result"`` key."""
    structured = _call_tool(server, name, arguments)
    assert isinstance(structured, dict) and list(structured) == ["result"]
    return structured["result"]


def _create_payload(**overrides: Any) -> dict[str, Any]:
    """Build a valid ``create_notification`` argument dict."""
    payload = {
        "title": "Water the plants",
        "description": "Water the plants in the living room.",
        "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        "recurrence": "none",
        "end_date": None,
        "recipients": ["+12015550123"],
    }
    payload.update(overrides)
    return payload


def test_create_server_registers_all_tools(server: FastMCP):
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "list_people",
        "list_notifications",
        "create_notification",
        "update_notification",
        "delete_notification",
        "list_calendar_events",
        "send_test_sms",
        "list_topics",
        "create_topic",
        "run_topic",
        "list_topic_summaries",
    }


def test_list_people_returns_household_people(server: FastMCP, mcp_session: Session):
    mcp_session.add(Person(name="Jared", color="#9c6b15", is_active=True))
    mcp_session.add(Person(name="Jordan", color="#2f6f68", is_active=True))
    mcp_session.commit()

    people = _call_list_tool(server, "list_people")
    assert [person["name"] for person in people] == ["Jared", "Jordan"]
    assert people[0]["color"] == "#9c6b15"


def test_create_then_list_round_trip(server: FastMCP, mcp_session: Session):
    created = _call_tool(server, "create_notification", _create_payload())
    assert created["occurrence_count"] == 1
    assert created["recipients"] == ["+12015550123"]

    listed = _call_list_tool(server, "list_notifications", {"status": "upcoming"})
    match = [item for item in listed if item["id"] == created["id"]]
    assert len(match) == 1
    assert match[0]["title"] == "Water the plants"

    past = _call_list_tool(server, "list_notifications", {"status": "past"})
    assert all(item["id"] != created["id"] for item in past)


def test_create_notification_past_scheduled_at_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(
            server,
            "create_notification",
            _create_payload(scheduled_at=(datetime.now(UTC) - timedelta(days=1)).isoformat()),
        )
    assert isinstance(excinfo.value.__cause__, ServiceValidationError)


def test_create_notification_recurrence_without_end_date_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(server, "create_notification", _create_payload(recurrence="weekly"))
    assert isinstance(excinfo.value.__cause__, PydanticValidationError)


def test_create_notification_bad_phone_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(server, "create_notification", _create_payload(recipients=["not-a-phone"]))
    assert isinstance(excinfo.value.__cause__, PydanticValidationError)


def test_update_notification_title_only(server: FastMCP):
    created = _call_tool(server, "create_notification", _create_payload())

    updated = _call_tool(
        server,
        "update_notification",
        {"notification_id": created["id"], "title": "Water the ferns"},
    )
    assert updated["title"] == "Water the ferns"
    assert updated["description"] == created["description"]


def test_update_notification_unknown_id_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(
            server, "update_notification", {"notification_id": str(uuid.uuid4()), "title": "x"}
        )
    assert isinstance(excinfo.value.__cause__, NotFoundError)


def test_delete_notification(server: FastMCP):
    created = _call_tool(server, "create_notification", _create_payload())

    result = _call_tool(server, "delete_notification", {"notification_id": created["id"]})
    assert result == {"deleted": True, "notification_id": created["id"]}

    listed = _call_list_tool(server, "list_notifications", {"status": "upcoming"})
    assert all(item["id"] != created["id"] for item in listed)


def test_list_calendar_events_excludes_out_of_range(server: FastMCP, mcp_session: Session):
    base = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    rows = [
        ("Before", base - timedelta(days=1)),
        ("Start day", base),
        ("Mid range", base + timedelta(days=2)),
        ("End day", base + timedelta(days=5, hours=7)),
        ("After", base + timedelta(days=6)),
    ]
    for title, starts_at in rows:
        mcp_session.add(
            CalendarEvent(
                kind=CalendarEventKind.PERSONAL,
                title=title,
                description=None,
                starts_at=starts_at,
                status=CalendarEventStatus.PENDING,
            )
        )
    mcp_session.commit()

    events = _call_list_tool(
        server,
        "list_calendar_events",
        {"start": base.date().isoformat(), "end": (base + timedelta(days=5)).date().isoformat()},
    )
    assert [event["title"] for event in events] == ["Start day", "Mid range", "End day"]


def test_list_calendar_events_start_after_end_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_list_tool(
            server, "list_calendar_events", {"start": "2026-12-31", "end": "2026-12-25"}
        )
    assert isinstance(excinfo.value.__cause__, ServiceValidationError)


def test_send_test_sms_with_fake_provider(server: FastMCP):
    result = _call_tool(server, "send_test_sms", {"to": "+12015550123", "body": "hello"})
    assert result["ok"] is True
    assert result["error"] is None


class _FakeSearchProvider:
    """Minimal ``SearchProvider`` returning canned results."""

    name = "fake"

    def __init__(self, results: list[SearchResult]) -> None:
        self._results = results

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        return list(self._results[:max_results])


def test_create_then_list_topics_round_trip(server: FastMCP):
    created = _call_tool(
        server,
        "create_topic",
        {"name": "Rain watch", "query": "rain forecast bay area"},
    )
    assert created["name"] == "Rain watch"
    assert created["tolerance"] == "moderate"
    assert created["next_run_at"] is not None

    topics = _call_list_tool(server, "list_topics")
    assert [topic["id"] for topic in topics] == [created["id"]]


def test_create_topic_duplicate_name_is_tool_error(server: FastMCP):
    _call_tool(server, "create_topic", {"name": "Rain watch", "query": "rain"})
    with pytest.raises(ToolError) as excinfo:
        _call_tool(server, "create_topic", {"name": "Rain watch", "query": "snow"})
    assert isinstance(excinfo.value.__cause__, TopicNameTakenError)


def test_run_topic_stores_summaries_and_dedupes(server: FastMCP, monkeypatch: pytest.MonkeyPatch):
    created = _call_tool(
        server,
        "create_topic",
        {"name": "Rain watch", "query": "rain forecast bay area"},
    )
    provider = _FakeSearchProvider(
        [
            SearchResult(
                title="Heavy rain expected",
                snippet="Rain all week across the bay area.",
                link="https://example.com/rain",
                source="example.com",
            )
        ]
    )
    monkeypatch.setattr(topic_service, "get_search_provider", lambda: provider)
    monkeypatch.setattr(
        topic_service, "_default_summarizer", lambda title, snippet: (title, "A rainy week ahead.")
    )

    first = _call_tool(server, "run_topic", {"topic_id": created["id"]})
    assert first["searched"] == 1
    assert first["stored"] == 1
    assert first["duplicates"] == 0

    second = _call_tool(server, "run_topic", {"topic_id": created["id"]})
    assert second["stored"] == 0
    assert second["duplicates"] == 1


def test_run_topic_unknown_id_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(server, "run_topic", {"topic_id": str(uuid.uuid4())})
    assert isinstance(excinfo.value.__cause__, TopicNotFoundError)


def test_list_topic_summaries_with_limit(server: FastMCP, monkeypatch: pytest.MonkeyPatch):
    created = _call_tool(
        server,
        "create_topic",
        {"name": "Rain watch", "query": "rain forecast bay area"},
    )
    provider = _FakeSearchProvider(
        [
            SearchResult(
                title="Heavy rain expected",
                snippet="Rain all week across the bay area.",
                link="https://example.com/rain",
                source="example.com",
            ),
            SearchResult(
                title="Storms overnight",
                snippet="Thunderstorms roll through the bay area.",
                link="https://example.com/storm",
                source="example.com",
            ),
            SearchResult(
                title="Clear skies Friday",
                snippet="No rain expected for the bay area.",
                link="https://example.com/clear",
                source="example.com",
            ),
        ]
    )
    monkeypatch.setattr(topic_service, "get_search_provider", lambda: provider)
    monkeypatch.setattr(
        topic_service, "_default_summarizer", lambda title, snippet: (title, snippet)
    )

    run = _call_tool(server, "run_topic", {"topic_id": created["id"]})
    assert run["stored"] == 3

    summaries = _call_list_tool(
        server, "list_topic_summaries", {"topic_id": created["id"], "limit": 2}
    )
    assert len(summaries) == 2
    assert all(summary["topic_id"] == created["id"] for summary in summaries)


def test_list_topic_summaries_unknown_topic_is_tool_error(server: FastMCP):
    with pytest.raises(ToolError) as excinfo:
        _call_list_tool(server, "list_topic_summaries", {"topic_id": str(uuid.uuid4())})
    assert isinstance(excinfo.value.__cause__, TopicNotFoundError)
