"""Tests for the background notification worker.

Covers the claim path (due-only selection, idempotency under concurrent
workers), delivery finalization (success, provider failure, deleted
notification), and the poll loop's shutdown behavior. Uses the
``db_session`` fixture so every test rolls back.
"""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.models.calendar_event import CalendarEvent, CalendarEventKind, CalendarEventStatus
from app.models.notification import Notification, Recurrence
from app.models.notification_recipient import NotificationRecipient
from app.services.notifications import delete_notification
from app.services.sms import FakeSender, SendResult
from app.worker import _run_poll_loop, claim_due_events, process_due_events

PHONE = "+15550001111"
PAST = timedelta(minutes=1)
FUTURE = timedelta(hours=1)


class FailingSender:
    """An SMS sender that records messages but always fails."""

    def __init__(self, error: str = "Twilio API error: bad number") -> None:
        self.error = error
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, body: str) -> SendResult:
        """Record the message and report failure without raising."""
        self.sent.append((to, body))
        return SendResult(ok=False, error=self.error)


def _make_notification(
    session: Session, title: str = "Pick up milk", description: str = "2 liters"
) -> Notification:
    """Insert a notification with one recipient and return it."""
    notification = Notification(
        title=title,
        description=description,
        scheduled_at=datetime.now(UTC) + FUTURE,
        recurrence=Recurrence.NONE,
    )
    session.add(notification)
    session.flush()
    session.add(NotificationRecipient(notification_id=notification.id, phone_e164=PHONE))
    session.flush()
    return notification


def _make_event(
    session: Session,
    *,
    starts_at: datetime,
    notification_id: uuid.UUID | None = None,
    title: str = "Pick up milk",
    description: str | None = "2 liters",
) -> CalendarEvent:
    """Insert a pending calendar event and return it."""
    event = CalendarEvent(
        kind=CalendarEventKind.NOTIFICATION,
        title=title,
        description=description,
        starts_at=starts_at,
        notification_id=notification_id,
        status=CalendarEventStatus.PENDING,
    )
    session.add(event)
    session.flush()
    return event


def test_claim_due_events_only_claims_due(db_session: Session) -> None:
    """Only events with ``starts_at <= now`` are claimed; future ones wait."""
    now = datetime.now(UTC)
    due = _make_event(db_session, starts_at=now - PAST)
    future = _make_event(db_session, starts_at=now + FUTURE)

    claimed = claim_due_events(db_session, now)

    assert claimed == [due.id]
    db_session.refresh(future)
    assert future.status is CalendarEventStatus.PENDING


def test_claim_is_idempotent(db_session: Session) -> None:
    """A second worker's identical claim matches no pending rows."""
    now = datetime.now(UTC)
    _make_event(db_session, starts_at=now - PAST)

    first = claim_due_events(db_session, now)
    second = claim_due_events(db_session, now)

    assert len(first) == 1
    assert second == []


def test_success_marks_sent(db_session: Session) -> None:
    """All recipients delivered finalizes the event as ``sent`` with ``sent_at``."""
    now = datetime.now(UTC)
    notification = _make_notification(db_session)
    event = _make_event(db_session, starts_at=now - PAST, notification_id=notification.id)
    sender = FakeSender()

    claimed = process_due_events(db_session, sender)

    assert claimed == 1
    db_session.refresh(event)
    assert event.status is CalendarEventStatus.SENT
    assert event.sent_at is not None
    assert event.error is None
    assert sender.sent == [(PHONE, "Pick up milk\n2 liters")]


def test_provider_failure_marks_failed(db_session: Session) -> None:
    """Any recipient failure finalizes the event as ``failed`` with the error."""
    now = datetime.now(UTC)
    notification = _make_notification(db_session)
    event = _make_event(db_session, starts_at=now - PAST, notification_id=notification.id)
    sender = FailingSender()

    process_due_events(db_session, sender)

    assert len(sender.sent) == 1
    db_session.refresh(event)
    assert event.status is CalendarEventStatus.FAILED
    assert event.sent_at is None
    assert event.error is not None
    assert PHONE in event.error
    assert "bad number" in event.error


def test_deleted_notification_event_still_delivers(db_session: Session) -> None:
    """An event whose notification was deleted has no recipients and sends vacuously."""
    now = datetime.now(UTC)
    notification = _make_notification(db_session)
    event = _make_event(db_session, starts_at=now - PAST, notification_id=notification.id)
    delete_notification(db_session, notification.id)
    db_session.refresh(event)
    assert event.notification_id is None
    sender = FakeSender()

    process_due_events(db_session, sender)

    db_session.refresh(event)
    assert event.status is CalendarEventStatus.SENT
    assert event.sent_at is not None
    assert sender.sent == []


def test_poll_loop_respects_shutdown(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """A pre-set stop flag means the loop exits without polling."""
    now = datetime.now(UTC)
    event = _make_event(db_session, starts_at=now - PAST)
    monkeypatch.setattr("app.worker.SessionLocal", sessionmaker(bind=db_session.get_bind()))

    stop = threading.Event()
    stop.set()
    _run_poll_loop(stop, 60, FakeSender())

    db_session.refresh(event)
    assert event.status is CalendarEventStatus.PENDING


def test_poll_loop_finishes_in_flight_batch_on_stop(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stop requested mid-batch still finalizes the in-flight events."""
    now = datetime.now(UTC)
    notification = _make_notification(db_session)
    event = _make_event(db_session, starts_at=now - PAST, notification_id=notification.id)
    monkeypatch.setattr("app.worker.SessionLocal", sessionmaker(bind=db_session.get_bind()))
    stop = threading.Event()

    class StoppingSender:
        """A sender that requests a stop while delivering."""

        def send(self, to: str, body: str) -> SendResult:
            stop.set()
            return SendResult(ok=True, provider_message_id="fake-stop")

    _run_poll_loop(stop, 60, StoppingSender())

    db_session.refresh(event)
    assert event.status is CalendarEventStatus.SENT
    assert event.sent_at is not None
