"""In-process tests for the FastMCP stdio server (``app.mcp_server``).

The MCP tools are thin wrappers over the service layer, so these tests drive
them in-process through ``FastMCP.call_tool`` against the same per-test
rolled-back database the API tests use. ``call_tool`` returns
``(content, structured)`` tuples; list-returning tools wrap their items under
a ``"result"`` key.
"""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.engine import Connection, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.mcp_server import mcp
from app.models.calendar_event import (
    CalendarEvent,
    CalendarEventKind,
    CalendarEventStatus,
)
from app.models.person import Person
from app.services.notifications import NotFoundError
from app.services.notifications import ValidationError as ServiceValidationError


@pytest.fixture()
def mcp_session(
    migrated_test_database: None,
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Session]:
    """Yield a per-test rolled-back session and bind the MCP server to it.

    ``app.mcp_server.SessionLocal`` is patched to a sessionmaker on the same
    connection, so the tools read and write inside the test transaction.
    """
    engine: Engine = create_engine(test_database_url)
    connection: Connection = engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection)
    monkeypatch.setattr("app.mcp_server.SessionLocal", session_factory)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


def _call_tool(name: str, arguments: dict[str, Any] | None = None) -> Any:
    """Call an MCP tool in-process and return its structured result."""
    result = asyncio.run(mcp.call_tool(name, arguments or {}))
    assert isinstance(result, tuple)
    return result[1]


def _call_list_tool(name: str, arguments: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Call a list-returning MCP tool and unwrap the ``"result"`` key."""
    structured = _call_tool(name, arguments)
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


def test_list_people_returns_household_people(mcp_session):
    mcp_session.add(Person(name="Jared", color="#9c6b15", is_active=True))
    mcp_session.add(Person(name="Jordan", color="#2f6f68", is_active=True))
    mcp_session.commit()

    people = _call_list_tool("list_people")
    assert [person["name"] for person in people] == ["Jared", "Jordan"]
    assert people[0]["color"] == "#9c6b15"


def test_create_then_list_round_trip(mcp_session):
    created = _call_tool("create_notification", _create_payload())
    assert created["occurrence_count"] == 1
    assert created["recipients"] == ["+12015550123"]

    listed = _call_list_tool("list_notifications", {"status": "upcoming"})
    match = [item for item in listed if item["id"] == created["id"]]
    assert len(match) == 1
    assert match[0]["title"] == "Water the plants"

    past = _call_list_tool("list_notifications", {"status": "past"})
    assert all(item["id"] != created["id"] for item in past)


def test_create_notification_past_scheduled_at_is_tool_error(mcp_session):
    with pytest.raises(ToolError) as excinfo:
        _call_tool(
            "create_notification",
            _create_payload(scheduled_at=(datetime.now(UTC) - timedelta(days=1)).isoformat()),
        )
    assert isinstance(excinfo.value.__cause__, ServiceValidationError)


def test_create_notification_recurrence_without_end_date_is_tool_error(mcp_session):
    with pytest.raises(ToolError) as excinfo:
        _call_tool("create_notification", _create_payload(recurrence="weekly"))
    assert isinstance(excinfo.value.__cause__, PydanticValidationError)


def test_create_notification_bad_phone_is_tool_error(mcp_session):
    with pytest.raises(ToolError) as excinfo:
        _call_tool("create_notification", _create_payload(recipients=["not-a-phone"]))
    assert isinstance(excinfo.value.__cause__, PydanticValidationError)


def test_update_notification_title_only(mcp_session):
    created = _call_tool("create_notification", _create_payload())

    updated = _call_tool(
        "update_notification",
        {"notification_id": created["id"], "title": "Water the ferns"},
    )
    assert updated["title"] == "Water the ferns"
    assert updated["description"] == created["description"]


def test_update_notification_unknown_id_is_tool_error(mcp_session):
    with pytest.raises(ToolError) as excinfo:
        _call_tool("update_notification", {"notification_id": str(uuid.uuid4()), "title": "x"})
    assert isinstance(excinfo.value.__cause__, NotFoundError)


def test_delete_notification(mcp_session):
    created = _call_tool("create_notification", _create_payload())

    result = _call_tool("delete_notification", {"notification_id": created["id"]})
    assert result == {"deleted": True, "notification_id": created["id"]}

    listed = _call_list_tool("list_notifications", {"status": "upcoming"})
    assert all(item["id"] != created["id"] for item in listed)


def test_list_calendar_events_excludes_out_of_range(mcp_session):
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
        "list_calendar_events",
        {"start": base.date().isoformat(), "end": (base + timedelta(days=5)).date().isoformat()},
    )
    assert [event["title"] for event in events] == ["Start day", "Mid range", "End day"]


def test_list_calendar_events_start_after_end_is_tool_error(mcp_session):
    with pytest.raises(ToolError) as excinfo:
        _call_list_tool("list_calendar_events", {"start": "2026-12-31", "end": "2026-12-25"})
    assert isinstance(excinfo.value.__cause__, ServiceValidationError)


def test_send_test_sms_with_fake_provider(mcp_session):
    result = _call_tool("send_test_sms", {"to": "+12015550123", "body": "hello"})
    assert result["ok"] is True
    assert result["error"] is None
