"""Model-level tests: cascade deletes, unique constraints, enum round-trips.

These tests exercise the database behavior that the models declare (FK
``ondelete=CASCADE``, the recipient unique constraint, and the Postgres ENUM
columns) rather than ORM in-memory state.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.calendar_event import CalendarEvent, CalendarEventKind, CalendarEventStatus
from app.models.notification import Notification, Recurrence
from app.models.notification_recipient import NotificationRecipient


def _make_notification(session: Session) -> Notification:
    """Create and commit a notification, returning it."""
    notification = Notification(
        title="Water the plants",
        description="Water the plants in the living room.",
        scheduled_at=datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        recurrence=Recurrence.WEEKLY,
    )
    session.add(notification)
    session.commit()
    return notification


def test_cascade_delete_removes_recipients_and_events(db_session: Session):
    """Deleting a notification removes its recipients and expanded events."""
    notification = _make_notification(db_session)
    db_session.add_all(
        [
            NotificationRecipient(notification_id=notification.id, phone_e164="+15551234567"),
            NotificationRecipient(notification_id=notification.id, phone_e164="+15557654321"),
            CalendarEvent(
                kind=CalendarEventKind.NOTIFICATION,
                title="Water the plants",
                starts_at=datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
                notification_id=notification.id,
                status=CalendarEventStatus.PENDING,
            ),
            CalendarEvent(
                kind=CalendarEventKind.NOTIFICATION,
                title="Water the plants",
                starts_at=datetime(2027, 1, 1, 9, 0, tzinfo=UTC),
                notification_id=notification.id,
                status=CalendarEventStatus.PENDING,
            ),
        ]
    )
    db_session.commit()

    db_session.delete(notification)
    db_session.commit()

    recipient_count = db_session.scalar(
        select(func.count(NotificationRecipient.id)).where(
            NotificationRecipient.notification_id == notification.id
        )
    )
    event_count = db_session.scalar(
        select(func.count(CalendarEvent.id)).where(CalendarEvent.notification_id == notification.id)
    )
    assert recipient_count == 0
    assert event_count == 0


def test_recipient_phone_is_unique_per_notification(db_session: Session):
    """A second recipient with the same (notification_id, phone_e164) is rejected."""
    notification = _make_notification(db_session)
    db_session.add(
        NotificationRecipient(notification_id=notification.id, phone_e164="+15551234567")
    )
    db_session.flush()

    # A savepoint (nested transaction) absorbs the failed flush, leaving the
    # fixture's outer transaction intact for teardown.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                NotificationRecipient(notification_id=notification.id, phone_e164="+15551234567")
            )
            db_session.flush()


def test_enum_columns_round_trip(db_session: Session):
    """recurrence, status, and kind survive a write/read cycle as the same enum members."""
    notification = _make_notification(db_session)
    event = CalendarEvent(
        kind=CalendarEventKind.NOTIFICATION,
        title="Water the plants",
        starts_at=datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        notification_id=notification.id,
        status=CalendarEventStatus.PENDING,
    )
    db_session.add(event)
    db_session.commit()
    db_session.expire_all()

    reloaded_notification = db_session.get(Notification, notification.id)
    reloaded_event = db_session.get(CalendarEvent, event.id)

    assert reloaded_notification is not None
    assert reloaded_event is not None
    assert reloaded_notification.recurrence == Recurrence.WEEKLY
    assert reloaded_event.kind == CalendarEventKind.NOTIFICATION
    assert reloaded_event.status == CalendarEventStatus.PENDING
    assert reloaded_event.notification_id == notification.id
