"""Notification and calendar business logic.

Owns all notification behavior: occurrence expansion, notification CRUD
with pending-event regeneration, and the calendar/people queries consumed by
the HTTP API (and later the MCP server). Routes stay thin and delegate here.
"""

import calendar
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.calendar_event import CalendarEvent, CalendarEventKind, CalendarEventStatus
from app.models.notification import Notification, Recurrence
from app.models.notification_recipient import NotificationRecipient
from app.models.person import Person
from app.schemas.notifications import (
    CalendarEventRead,
    NotificationCreated,
    NotificationRead,
    PersonRead,
)

DEFAULT_HORIZON_DAYS = 90
NEXT_OCCURRENCE_LIMIT = 5


class NotificationServiceError(Exception):
    """Base class for notification service errors.

    Carries the HTTP status, stable error code, and details that routes
    serialize into the standard error body.

    Attributes:
        message: Human-readable explanation.
        details: Optional structured error context.
    """

    status_code = 500
    code = "internal-error"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(NotificationServiceError):
    """The requested notification does not exist."""

    status_code = 404
    code = "not-found"


class ValidationError(NotificationServiceError):
    """The request is semantically invalid (422)."""

    status_code = 422
    code = "validation-error"


def expand_occurrences(
    scheduled_at: datetime,
    recurrence: Recurrence,
    end_date: date | None = None,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> list[datetime]:
    """Expand a schedule into concrete occurrence datetimes.

    ``none`` yields a single occurrence at ``scheduled_at``. Recurring
    schedules repeat until ``end_date`` (inclusive) or ``horizon_days`` past
    ``scheduled_at``, whichever comes sooner. Monthly recurrences keep the
    anchor's time of day and clamp to the last day of shorter months.

    Args:
        scheduled_at: Anchor datetime of the first occurrence.
        recurrence: Recurrence rule.
        end_date: Inclusive final date for recurring schedules. When omitted,
            the horizon bounds the expansion.
        horizon_days: How many days past ``scheduled_at`` to expand when no
            ``end_date`` is set (default 90).

    Returns:
        Occurrence datetimes in ascending order, mirroring the input's
        timezone (aware in, aware out).
    """
    if recurrence is Recurrence.NONE:
        return [scheduled_at]

    horizon = scheduled_at.date() + timedelta(days=horizon_days)
    bound = min(end_date, horizon) if end_date is not None else horizon
    if scheduled_at.date() > bound:
        return []

    anchor_date = scheduled_at.date()
    anchor_time = scheduled_at.timetz()
    occurrences: list[datetime] = []

    if recurrence is Recurrence.DAILY:
        current = anchor_date
        while current <= bound:
            occurrences.append(datetime.combine(current, anchor_time))
            current += timedelta(days=1)
    elif recurrence is Recurrence.WEEKLY:
        current = anchor_date
        while current <= bound:
            occurrences.append(datetime.combine(current, anchor_time))
            current += timedelta(weeks=1)
    else:  # Recurrence.MONTHLY
        offset = 0
        while True:
            month_date = _add_months(anchor_date, offset)
            if month_date > bound:
                break
            occurrences.append(datetime.combine(month_date, anchor_time))
            offset += 1
    return occurrences


def create_notification(
    session: Session,
    *,
    title: str,
    description: str,
    scheduled_at: datetime,
    recurrence: Recurrence,
    end_date: date | None,
    recipients: list[str],
    created_by: uuid.UUID | None = None,
) -> NotificationCreated:
    """Create a notification with its recipients and expanded pending events.

    Args:
        session: Database session for the operation.
        title: Display title.
        description: Detail text; becomes the SMS body.
        scheduled_at: When the first occurrence is due (UTC).
        recurrence: Recurrence rule.
        end_date: Inclusive end of a recurring schedule.
        recipients: E.164 phone numbers that receive the notification.
        created_by: Person who created the notification, if any.

    Returns:
        The created notification plus the occurrence count.

    Raises:
        ValidationError: If the schedule is invalid (past ``scheduled_at``,
            missing ``end_date`` for a recurring schedule, ``end_date`` before
            ``scheduled_at``, or empty ``recipients``).
    """
    errors = _validate_schedule(
        _ensure_aware(scheduled_at), recurrence, end_date, recipients, require_future=True
    )
    if errors:
        raise ValidationError("Notification schedule is invalid.", details={"errors": errors})

    notification = Notification(
        title=title,
        description=description,
        scheduled_at=_ensure_aware(scheduled_at),
        recurrence=recurrence,
        end_date=end_date,
        created_by=created_by,
    )
    session.add(notification)
    session.flush()
    _set_recipients(session, notification.id, recipients)
    occurrences = expand_occurrences(_ensure_aware(scheduled_at), recurrence, end_date)
    _add_pending_events(session, notification, occurrences)
    session.commit()
    return _to_created(session, notification, occurrence_count=len(occurrences))


def update_notification(
    session: Session,
    notification_id: uuid.UUID,
    changes: dict[str, Any],
) -> NotificationRead:
    """Apply a partial update to a notification.

    Changing ``scheduled_at``, ``recurrence``, ``end_date``, or
    ``recipients`` regenerates the notification's future pending events:
    existing ``pending`` events with ``starts_at > now`` are deleted and the
    schedule is re-expanded. Past pending events and delivered history are
    left untouched.

    Args:
        session: Database session for the operation.
        notification_id: Notification to update.
        changes: Partial update fields, as produced by
            ``NotificationUpdate.model_dump(exclude_unset=True)``.

    Returns:
        The updated notification.

    Raises:
        NotFoundError: If the notification does not exist.
        ValidationError: If the merged schedule is invalid.
    """
    notification = _get_notification_or_raise(session, notification_id)

    if "scheduled_at" in changes and changes["scheduled_at"] is None:
        raise ValidationError(
            "Notification schedule is invalid.",
            details={"errors": ["scheduled_at cannot be null"]},
        )
    if "recurrence" in changes and changes["recurrence"] is None:
        raise ValidationError(
            "Notification schedule is invalid.",
            details={"errors": ["recurrence cannot be null"]},
        )

    new_scheduled_at = _ensure_aware(changes.get("scheduled_at", notification.scheduled_at))
    new_recurrence = changes.get("recurrence", notification.recurrence)
    new_end_date = changes.get("end_date", notification.end_date)
    new_recipients = changes.get("recipients")

    existing_recipients = [r.phone_e164 for r in notification.recipients]
    errors = _validate_schedule(
        new_scheduled_at,
        new_recurrence,
        new_end_date,
        new_recipients if new_recipients is not None else existing_recipients,
        require_future=False,
    )
    if errors:
        raise ValidationError("Notification schedule is invalid.", details={"errors": errors})

    if "title" in changes and changes["title"] is not None:
        notification.title = changes["title"]
    if "description" in changes and changes["description"] is not None:
        notification.description = changes["description"]

    if "scheduled_at" in changes or "recurrence" in changes or "end_date" in changes:
        notification.scheduled_at = new_scheduled_at
        notification.recurrence = new_recurrence
        notification.end_date = new_end_date
        _delete_future_pending_events(session, notification.id)
        occurrences = [
            occurrence
            for occurrence in expand_occurrences(new_scheduled_at, new_recurrence, new_end_date)
            if occurrence > datetime.now(UTC)
        ]
        _add_pending_events(session, notification, occurrences)

    if new_recipients is not None:
        _set_recipients(session, notification.id, new_recipients)

    session.commit()
    return _to_read(session, notification)


def delete_notification(session: Session, notification_id: uuid.UUID) -> None:
    """Delete a notification, its recipients, and its future pending events.

    Sent and failed events are kept as calendar history; their
    ``notification_id`` is nulled so they survive the row's FK cascade.

    Args:
        session: Database session for the operation.
        notification_id: Notification to delete.

    Raises:
        NotFoundError: If the notification does not exist.
    """
    notification = _get_notification_or_raise(session, notification_id)

    future_pending = (
        session.execute(
            select(CalendarEvent).where(
                CalendarEvent.notification_id == notification_id,
                CalendarEvent.status == CalendarEventStatus.PENDING,
                CalendarEvent.starts_at > datetime.now(UTC),
            )
        )
        .scalars()
        .all()
    )
    for event in future_pending:
        session.delete(event)

    remaining = (
        session.execute(
            select(CalendarEvent).where(CalendarEvent.notification_id == notification_id)
        )
        .scalars()
        .all()
    )
    for event in remaining:
        event.notification_id = None

    session.delete(notification)
    session.commit()


def get_notification(session: Session, notification_id: uuid.UUID) -> NotificationRead:
    """Return a single notification with recipients and next occurrences.

    Args:
        session: Database session for the operation.
        notification_id: Notification to fetch.

    Returns:
        The notification.

    Raises:
        NotFoundError: If the notification does not exist.
    """
    notification = _get_notification_or_raise(session, notification_id)
    return _to_read(session, notification)


def list_notifications(
    session: Session, status: Literal["upcoming", "past"]
) -> list[NotificationRead]:
    """List notifications, ordered by ``scheduled_at``.

    A notification is ``upcoming`` while it has at least one ``pending``
    event in the future; once every occurrence has been delivered or removed
    it is ``past``.

    Args:
        session: Database session for the operation.
        status: ``upcoming`` or ``past``.

    Returns:
        The matching notifications.
    """
    upcoming_ids = (
        select(CalendarEvent.notification_id)
        .where(
            CalendarEvent.notification_id.is_not(None),
            CalendarEvent.status == CalendarEventStatus.PENDING,
            CalendarEvent.starts_at > datetime.now(UTC),
        )
        .distinct()
    )
    stmt = select(Notification).order_by(Notification.scheduled_at)
    if status == "upcoming":
        stmt = stmt.where(Notification.id.in_(upcoming_ids))
    else:
        stmt = stmt.where(Notification.id.not_in(upcoming_ids))
    return [_to_read(session, notification) for notification in session.execute(stmt).scalars()]


def list_calendar_events(session: Session, start: date, end: date) -> list[CalendarEventRead]:
    """List calendar events starting within ``[start, end]`` (inclusive).

    Personal (non-notification) events are included like any other. Each
    event's ``color`` is the accent color of the person who created its
    source notification, or ``null`` for personal events or unknown creators.

    Args:
        session: Database session for the operation.
        start: First calendar day (inclusive, UTC).
        end: Last calendar day (inclusive, UTC).

    Returns:
        Events ordered by ``starts_at``.

    Raises:
        ValidationError: If ``start`` is after ``end``.
    """
    if start > end:
        raise ValidationError(
            "start must be on or before end.",
            details={"errors": ["start must be on or before end"]},
        )

    day_start = datetime(start.year, start.month, start.day, tzinfo=UTC)
    day_end = datetime(end.year, end.month, end.day, tzinfo=UTC) + timedelta(days=1)
    events = (
        session.execute(
            select(CalendarEvent)
            .where(CalendarEvent.starts_at >= day_start, CalendarEvent.starts_at < day_end)
            .order_by(CalendarEvent.starts_at)
        )
        .scalars()
        .all()
    )

    notification_ids = [e.notification_id for e in events if e.notification_id is not None]
    color_by_notification: dict[uuid.UUID, str | None] = {}
    if notification_ids:
        rows = session.execute(
            select(Notification.id, Person.color)
            .join(Person, Notification.created_by == Person.id, isouter=True)
            .where(Notification.id.in_(notification_ids))
        ).all()
        color_by_notification = {row[0]: row[1] for row in rows}

    return [
        CalendarEventRead(
            id=e.id,
            kind=e.kind,
            title=e.title,
            description=e.description,
            starts_at=e.starts_at,
            ends_at=e.ends_at,
            notification_id=e.notification_id,
            status=e.status,
            sent_at=e.sent_at,
            error=e.error,
            color=color_by_notification.get(e.notification_id) if e.notification_id else None,
        )
        for e in events
    ]


def list_people(session: Session) -> list[PersonRead]:
    """List household people ordered by name.

    Args:
        session: Database session for the operation.

    Returns:
        All people, active or not.
    """
    people = session.execute(select(Person).order_by(Person.name)).scalars().all()
    return [PersonRead.model_validate(person) for person in people]


def _add_months(base: date, months: int) -> date:
    """Return ``base`` shifted forward by ``months`` months.

    The day is clamped to the last day of the target month (e.g. Jan 31 +
    1 month = Feb 28/29), recomputed from the anchor each step so monthly
    recurrences never drift.

    Args:
        base: Anchor date.
        months: Months to add.

    Returns:
        The shifted date.
    """
    month_index = base.month - 1 + months
    year = base.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(base.day, last_day))


def _validate_schedule(
    scheduled_at: datetime,
    recurrence: Recurrence,
    end_date: date | None,
    recipients: list[str],
    require_future: bool,
) -> list[str]:
    """Collect semantic schedule-validation errors.

    Args:
        scheduled_at: First-occurrence time (UTC).
        recurrence: Recurrence rule.
        end_date: Inclusive end of a recurring schedule.
        recipients: Recipient phone numbers.
        require_future: Whether ``scheduled_at`` must be in the future.

    Returns:
        Human-readable error strings; empty when the schedule is valid.
    """
    errors: list[str] = []
    if require_future and scheduled_at <= datetime.now(UTC):
        errors.append("scheduled_at must be in the future")
    if recurrence != Recurrence.NONE and end_date is None:
        errors.append("end_date is required when recurrence is not 'none'")
    if end_date is not None and end_date < scheduled_at.date():
        errors.append("end_date must be on or after the scheduled_at date")
    if not recipients:
        errors.append("recipients must not be empty")
    return errors


def _get_notification_or_raise(session: Session, notification_id: uuid.UUID) -> Notification:
    """Fetch a notification by id or raise ``NotFoundError``.

    Args:
        session: Database session for the operation.
        notification_id: Notification to fetch.

    Returns:
        The notification.

    Raises:
        NotFoundError: If the notification does not exist.
    """
    notification = session.get(Notification, notification_id)
    if notification is None:
        raise NotFoundError("Notification not found.", details={"id": str(notification_id)})
    return notification


def _set_recipients(session: Session, notification_id: uuid.UUID, recipients: list[str]) -> None:
    """Replace a notification's recipients with the given phone numbers.

    Duplicate numbers are collapsed, preserving first-seen order.

    Args:
        session: Database session for the operation.
        notification_id: Notification whose recipients are replaced.
        recipients: E.164 phone numbers.
    """
    session.execute(
        delete(NotificationRecipient).where(
            NotificationRecipient.notification_id == notification_id
        )
    )
    for phone in dict.fromkeys(recipients):
        session.add(NotificationRecipient(notification_id=notification_id, phone_e164=phone))


def _delete_future_pending_events(session: Session, notification_id: uuid.UUID) -> None:
    """Delete the notification's pending events with ``starts_at > now``.

    Args:
        session: Database session for the operation.
        notification_id: Notification whose future pending events are deleted.
    """
    session.execute(
        delete(CalendarEvent).where(
            CalendarEvent.notification_id == notification_id,
            CalendarEvent.status == CalendarEventStatus.PENDING,
            CalendarEvent.starts_at > datetime.now(UTC),
        )
    )


def _add_pending_events(
    session: Session, notification: Notification, occurrences: list[datetime]
) -> None:
    """Queue pending calendar events for the given occurrences.

    Occurrences at or before now are skipped so only future work is queued.

    Args:
        session: Database session for the operation.
        notification: Source notification.
        occurrences: Occurrence datetimes to queue.
    """
    now = datetime.now(UTC)
    for occurrence in occurrences:
        if occurrence <= now:
            continue
        session.add(
            CalendarEvent(
                kind=CalendarEventKind.NOTIFICATION,
                title=notification.title,
                description=notification.description,
                starts_at=occurrence,
                notification_id=notification.id,
                status=CalendarEventStatus.PENDING,
            )
        )


def _to_read(session: Session, notification: Notification) -> NotificationRead:
    """Serialize a notification to ``NotificationRead``.

    Args:
        session: Database session for the operation.
        notification: Notification to serialize.

    Returns:
        The read schema, with recipients and next occurrences populated.
    """
    return NotificationRead(
        id=notification.id,
        title=notification.title,
        description=notification.description,
        scheduled_at=notification.scheduled_at,
        recurrence=notification.recurrence,
        end_date=notification.end_date,
        created_by=notification.created_by,
        created_at=notification.created_at,
        recipients=[r.phone_e164 for r in notification.recipients],
        next_occurrences=_next_occurrences(session, notification.id),
    )


def _to_created(
    session: Session, notification: Notification, occurrence_count: int
) -> NotificationCreated:
    """Serialize a freshly created notification with its occurrence count.

    Args:
        session: Database session for the operation.
        notification: Notification to serialize.
        occurrence_count: Number of pending events the expansion produced.

    Returns:
        The created-notification schema.
    """
    return NotificationCreated(
        **_to_read(session, notification).model_dump(mode="python"),
        occurrence_count=occurrence_count,
    )


def _next_occurrences(session: Session, notification_id: uuid.UUID) -> list[datetime]:
    """Return the notification's next pending occurrence times, if any.

    Args:
        session: Database session for the operation.
        notification_id: Notification to query.

    Returns:
        Up to ``NEXT_OCCURRENCE_LIMIT`` pending times after now, ascending.
    """
    rows = session.execute(
        select(CalendarEvent.starts_at)
        .where(
            CalendarEvent.notification_id == notification_id,
            CalendarEvent.status == CalendarEventStatus.PENDING,
            CalendarEvent.starts_at > datetime.now(UTC),
        )
        .order_by(CalendarEvent.starts_at)
        .limit(NEXT_OCCURRENCE_LIMIT)
    ).scalars()
    return list(rows)


def _ensure_aware(value: datetime) -> datetime:
    """Return ``value`` with a timezone, assuming UTC when naive.

    Args:
        value: Input datetime.

    Returns:
        A timezone-aware UTC datetime.
    """
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
