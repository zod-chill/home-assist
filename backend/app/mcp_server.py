"""FastMCP stdio server exposing home data over the service layer.

Wraps the notification, calendar, and people services as MCP tools so an
MCP client (e.g. OpenCode) can read and manage household notifications
without knowing about SQLAlchemy or the HTTP API.

Tools are thin: input parsing and validation live in the Pydantic schemas
(``app.schemas.notifications``), business logic lives in
``app.services.notifications`` and ``app.services.sms``. Service errors
(``NotFoundError``, ``ValidationError``) propagate out of the tool and are
surfaced to the client as tool errors, never as silent success.

Run with ``python -m app.mcp_server`` (stdio transport).
"""

from dataclasses import asdict
from datetime import date
from typing import Any, Literal
from uuid import UUID

from mcp.server.fastmcp import FastMCP

from app.core.db import SessionLocal
from app.schemas.notifications import NotificationCreate, NotificationUpdate
from app.services import notifications as notification_service
from app.services.sms import get_sms_sender

mcp = FastMCP("home-assist")


@mcp.tool()
def list_people() -> list[dict[str, Any]]:
    """List household people ordered by name.

    Returns:
        One entry per person with ``id``, ``name``, ``color``, and
        ``is_active``.
    """
    session = SessionLocal()
    try:
        people = notification_service.list_people(session)
    finally:
        session.close()
    return [person.model_dump(mode="json") for person in people]


@mcp.tool()
def list_notifications(status: Literal["upcoming", "past"] = "upcoming") -> list[dict[str, Any]]:
    """List notifications ordered by scheduled time.

    Args:
        status: ``"upcoming"`` (at least one pending future occurrence) or
            ``"past"`` (every occurrence delivered or removed).

    Returns:
        One entry per notification with title, schedule, recipients, and
        upcoming occurrences.
    """
    session = SessionLocal()
    try:
        items = notification_service.list_notifications(session, status)
    finally:
        session.close()
    return [item.model_dump(mode="json") for item in items]


@mcp.tool()
def create_notification(
    title: str,
    description: str,
    scheduled_at: str,
    recurrence: str,
    end_date: str | None,
    recipients: list[str],
) -> dict[str, Any]:
    """Create a notification and queue its pending delivery events.

    Args:
        title: Short display title.
        description: Detail text; becomes the SMS body.
        scheduled_at: ISO-8601 datetime (UTC) of the first occurrence; must
            be in the future.
        recurrence: ``"none"``, ``"daily"``, ``"weekly"``, or ``"monthly"``.
        end_date: ISO-8601 date (``YYYY-MM-DD``), inclusive; required when
            ``recurrence`` is not ``"none"``.
        recipients: Non-empty list of E.164 phone numbers, e.g.
            ``"+12015550123"``.

    Returns:
        The created notification plus ``occurrence_count``.
    """
    payload = NotificationCreate.model_validate(
        {
            "title": title,
            "description": description,
            "scheduled_at": scheduled_at,
            "recurrence": recurrence,
            "end_date": end_date,
            "recipients": recipients,
        }
    )
    session = SessionLocal()
    try:
        created = notification_service.create_notification(
            session,
            title=payload.title,
            description=payload.description,
            scheduled_at=payload.scheduled_at,
            recurrence=payload.recurrence,
            end_date=payload.end_date,
            recipients=payload.recipients,
        )
    finally:
        session.close()
    return created.model_dump(mode="json")


@mcp.tool()
def update_notification(
    notification_id: str,
    title: str | None = None,
    description: str | None = None,
    scheduled_at: str | None = None,
    recurrence: str | None = None,
    end_date: str | None = None,
    recipients: list[str] | None = None,
) -> dict[str, Any]:
    """Partially update a notification.

    Only the arguments you provide are applied; omit an argument to leave
    that field unchanged. Changing ``scheduled_at``, ``recurrence``,
    ``end_date``, or ``recipients`` regenerates the notification's future
    pending events.

    Args:
        notification_id: UUID of the notification to update.
        title: Replacement display title.
        description: Replacement detail text.
        scheduled_at: Replacement ISO-8601 datetime (UTC).
        recurrence: Replacement rule: ``"none"``, ``"daily"``, ``"weekly"``,
            or ``"monthly"``.
        end_date: Replacement ISO-8601 date (``YYYY-MM-DD``), inclusive.
        recipients: Replacement list of E.164 phone numbers.

    Returns:
        The updated notification.
    """
    provided = {
        field: value
        for field, value in {
            "title": title,
            "description": description,
            "scheduled_at": scheduled_at,
            "recurrence": recurrence,
            "end_date": end_date,
            "recipients": recipients,
        }.items()
        if value is not None
    }
    changes = NotificationUpdate.model_validate(provided).model_dump(exclude_unset=True)
    session = SessionLocal()
    try:
        updated = notification_service.update_notification(session, UUID(notification_id), changes)
    finally:
        session.close()
    return updated.model_dump(mode="json")


@mcp.tool()
def delete_notification(notification_id: str) -> dict[str, Any]:
    """Delete a notification and its future pending events.

    Sent and failed events are kept as calendar history.

    Args:
        notification_id: UUID of the notification to delete.

    Returns:
        ``{"deleted": true, "notification_id": <id>}`` on success.
    """
    session = SessionLocal()
    try:
        notification_service.delete_notification(session, UUID(notification_id))
    finally:
        session.close()
    return {"deleted": True, "notification_id": notification_id}


@mcp.tool()
def list_calendar_events(start: str, end: str) -> list[dict[str, Any]]:
    """List calendar events starting within a day range.

    Args:
        start: First day (inclusive), ISO-8601 date ``YYYY-MM-DD`` (UTC).
        end: Last day (inclusive), ISO-8601 date ``YYYY-MM-DD`` (UTC).

    Returns:
        Events ordered by start time, each with title, kind, status, and
        delivery details.
    """
    session = SessionLocal()
    try:
        events = notification_service.list_calendar_events(
            session, date.fromisoformat(start), date.fromisoformat(end)
        )
    finally:
        session.close()
    return [event.model_dump(mode="json") for event in events]


@mcp.tool()
def send_test_sms(to: str, body: str) -> dict[str, Any]:
    """Send a test SMS through the configured provider.

    Uses the same sender the worker uses (``fake`` by default, ``twilio``
    when configured). Never fails the call: provider errors come back in
    the result.

    Args:
        to: Recipient phone number in E.164 format.
        body: The SMS text.

    Returns:
        ``ok``, ``provider_message_id`` (when accepted), and ``error``
        (when rejected).
    """
    result = get_sms_sender().send(to, body)
    return asdict(result)


def main() -> None:
    """Run the MCP server on the stdio transport (blocking)."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
