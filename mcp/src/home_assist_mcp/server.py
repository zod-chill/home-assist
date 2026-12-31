"""FastMCP server exposing home data over the service layer.

Wraps the notification, calendar, people, and topic-search services as MCP
tools so an MCP client (e.g. OpenCode) can read and manage household data
without knowing about SQLAlchemy or the HTTP API.

Tools are thin: input parsing and validation live in the Pydantic schemas
(``app.schemas.notifications``), business logic lives in
``app.services.notifications``, ``app.services.sms``, and
``app.services.topic_service``. Service errors (``NotFoundError``,
``ValidationError``) propagate out of the tool and are surfaced to the
client as tool errors, never as silent success.

Run with ``python -m home_assist_mcp`` (streamable-HTTP transport, reachable
from the home network) or construct one in-process with ``create_server()``.
"""

from dataclasses import asdict
from datetime import date
from typing import Any, Literal
from uuid import UUID

from app.models.topic import TopicTolerance
from app.schemas.notifications import NotificationCreate, NotificationUpdate
from app.services import notifications as notification_service
from app.services import topic_service
from app.services.sms import get_sms_sender
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from home_assist_mcp.config import get_settings
from home_assist_mcp.db import session_scope

INSTRUCTIONS = (
    "Home Assist household data: notifications (recurring reminders with "
    "SMS delivery), calendar events, people, and topic searches. Use "
    "list_notifications to see what is scheduled, create/update/delete to "
    "manage it, list_calendar_events to see the delivery timeline, and "
    "list_topics/create_topic/run_topic to manage and run topic searches."
)


def create_server() -> FastMCP:
    """Build a fresh FastMCP server with all home-assist tools registered.

    Returns:
        A configured ``FastMCP`` instance. Call ``.run()`` on it (or use it
        in-process) — the caller owns the lifecycle.
    """
    settings = get_settings()
    mcp = FastMCP(
        "home-assist",
        instructions=INSTRUCTIONS,
        host=settings.host,
        port=settings.port,
        streamable_http_path=settings.streamable_http_path,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=settings.enable_dns_rebinding_protection,
            allowed_hosts=settings.allowed_hosts,
            allowed_origins=settings.allowed_origins,
        ),
    )

    @mcp.tool()
    def list_people() -> list[dict[str, Any]]:
        """List household people ordered by name.

        Returns:
            One entry per person with ``id``, ``name``, ``color``, and
            ``is_active``.
        """
        with session_scope() as session:
            people = notification_service.list_people(session)
        return [person.model_dump(mode="json") for person in people]

    @mcp.tool()
    def list_notifications(
        status: Literal["upcoming", "past"] = "upcoming",
    ) -> list[dict[str, Any]]:
        """List notifications ordered by scheduled time.

        Args:
            status: ``"upcoming"`` (at least one pending future occurrence)
                or ``"past"`` (every occurrence delivered or removed).

        Returns:
            One entry per notification with title, schedule, recipients,
            and upcoming occurrences.
        """
        with session_scope() as session:
            items = notification_service.list_notifications(session, status)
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
            scheduled_at: ISO-8601 datetime (UTC) of the first occurrence;
                must be in the future.
            recurrence: ``"none"``, ``"daily"``, ``"weekly"``, or
                ``"monthly"``.
            end_date: ISO-8601 date (``YYYY-MM-DD``), inclusive; required
                when ``recurrence`` is not ``"none"``.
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
        with session_scope() as session:
            created = notification_service.create_notification(
                session,
                title=payload.title,
                description=payload.description,
                scheduled_at=payload.scheduled_at,
                recurrence=payload.recurrence,
                end_date=payload.end_date,
                recipients=payload.recipients,
            )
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

        Only the arguments you provide are applied; omit an argument to
        leave that field unchanged. Changing ``scheduled_at``,
        ``recurrence``, ``end_date``, or ``recipients`` regenerates the
        notification's future pending events.

        Args:
            notification_id: UUID of the notification to update.
            title: Replacement display title.
            description: Replacement detail text.
            scheduled_at: Replacement ISO-8601 datetime (UTC).
            recurrence: Replacement rule: ``"none"``, ``"daily"``,
                ``"weekly"``, or ``"monthly"``.
            end_date: Replacement ISO-8601 date (``YYYY-MM-DD``),
                inclusive.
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
        with session_scope() as session:
            updated = notification_service.update_notification(
                session, UUID(notification_id), changes
            )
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
        with session_scope() as session:
            notification_service.delete_notification(session, UUID(notification_id))
        return {"deleted": True, "notification_id": notification_id}

    @mcp.tool()
    def list_calendar_events(start: str, end: str) -> list[dict[str, Any]]:
        """List calendar events starting within a day range.

        Args:
            start: First day (inclusive), ISO-8601 date ``YYYY-MM-DD``
                (UTC).
            end: Last day (inclusive), ISO-8601 date ``YYYY-MM-DD`` (UTC).

        Returns:
            Events ordered by start time, each with title, kind, status,
            and delivery details.
        """
        with session_scope() as session:
            events = notification_service.list_calendar_events(
                session, date.fromisoformat(start), date.fromisoformat(end)
            )
        return [event.model_dump(mode="json") for event in events]

    @mcp.tool()
    def send_test_sms(to: str, body: str) -> dict[str, Any]:
        """Send a test SMS through the configured provider.

        Uses the same sender the worker uses (``fake`` by default,
        ``twilio`` when configured). Never fails the call: provider errors
        come back in the result.

        Args:
            to: Recipient phone number in E.164 format.
            body: The SMS text.

        Returns:
            ``ok``, ``provider_message_id`` (when accepted), and ``error``
            (when rejected).
        """
        result = get_sms_sender().send(to, body)
        return asdict(result)

    @mcp.tool()
    def list_topics() -> list[dict[str, Any]]:
        """List all topics, newest first.

        Returns:
            One entry per topic with name, query, tolerance, schedule,
            and last/next run timestamps.
        """
        with session_scope() as session:
            topics = topic_service.list_topics(session)
        return [topic.model_dump(mode="json") for topic in topics]

    @mcp.tool()
    def create_topic(
        name: str,
        query: str,
        tolerance: Literal["low", "moderate", "high"] = "moderate",
        interval_hours: int = 3,
        enabled: bool = True,
    ) -> dict[str, Any]:
        """Create a topic and schedule its first run.

        An enabled topic is due immediately; a disabled topic waits
        until it is enabled.

        Args:
            name: Unique display name.
            query: The search query text.
            tolerance: Noise-tolerance profile: ``"low"`` (strict),
                ``"moderate"`` (default), or ``"high"`` (permissive).
            interval_hours: Schedule cadence in hours (1–720).
            enabled: Whether the scheduler runs this topic.

        Returns:
            The created topic including ``next_run_at``.
        """
        with session_scope() as session:
            created = topic_service.create_topic(
                session,
                name=name,
                query=query,
                tolerance=TopicTolerance(tolerance),
                interval_hours=interval_hours,
                enabled=enabled,
            )
        return created.model_dump(mode="json")

    @mcp.tool()
    def run_topic(topic_id: str) -> dict[str, Any]:
        """Run a topic now, independent of its schedule.

        Searches, filters by the topic's tolerance profile, summarizes,
        dedupes against stored summaries, and stores the survivors. The
        topic's ``last_run_at`` and ``next_run_at`` are updated.

        Args:
            topic_id: UUID of the topic to run.

        Returns:
            Outcome counts: ``topic_id``, ``searched``, ``stored``,
            ``duplicates``, and ``filtered``.
        """
        with session_scope() as session:
            topic = topic_service.get_topic_orm(session, topic_id)
            result = topic_service.run_topic(session, topic)
        return result.model_dump(mode="json")

    @mcp.tool()
    def list_topic_summaries(topic_id: str, limit: int = 100) -> list[dict[str, Any]]:
        """List a topic's stored summaries, newest first.

        Args:
            topic_id: UUID of the topic.
            limit: Maximum rows to return (clamped to 1–500).

        Returns:
            One entry per summary with title, summary, source, link,
            relevance, and created_at.
        """
        with session_scope() as session:
            summaries = topic_service.list_topic_summaries(session, topic_id, limit)
        return [summary.model_dump(mode="json") for summary in summaries]

    return mcp


def main() -> None:
    """Run the MCP server on the streamable-HTTP transport (blocking)."""
    create_server().run(transport="streamable-http")


if __name__ == "__main__":
    main()
