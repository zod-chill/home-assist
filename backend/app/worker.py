"""Background worker — the cron-type delivery and topic-search process.

Polls two due-sets every tick: ``calendar_events`` for due ``pending``
occurrences (delivered by SMS through the provider-agnostic
:class:`~app.services.sms.SmsSender`) and ``topic`` rows for due topics
(searched, summarized, and stored by
:func:`app.services.topic_service.process_due_topics`). Runs as its own
process next to the API (``python -m app.worker``, or ``make worker`` for
development).

The poll path is the ``(status, starts_at)`` index on ``calendar_event``
and the ``(enabled, next_run_at)`` index on ``topic``. Claims are made
with conditional UPDATEs, so two workers polling at the same time can
never double-send an event or double-run a topic: the claim flips due
rows in place, and a concurrent worker's identical claim matches no rows.
"""

import logging
import signal
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from types import FrameType

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.models.calendar_event import CalendarEvent, CalendarEventStatus
from app.models.notification import Notification
from app.services.sms import SmsSender, get_sms_sender
from app.services.topic_service import process_due_topics

logger = logging.getLogger(__name__)

CLAIM_BATCH_SIZE = 50


def _compose_body(event: CalendarEvent) -> str:
    """Return the SMS body from the event's own text.

    The event is self-contained: its ``title`` and ``description`` were
    copied from the notification at expansion time, so events whose
    notification was later deleted still deliver.

    Args:
        event: The event to render.

    Returns:
        ``"{title}\\n{description}"``, or just the title when the event
        has no description.
    """
    if event.description is None:
        return event.title
    return f"{event.title}\n{event.description}"


def claim_due_events(
    session: Session, now: datetime, limit: int = CLAIM_BATCH_SIZE
) -> list[uuid.UUID]:
    """Atomically claim up to ``limit`` due pending events for this worker.

    The claim is an optimistic conditional UPDATE: due ``pending`` events
    are flipped to ``sent`` in place, and the ``returning`` ids are the
    events this worker owns. A concurrent worker's identical claim matches
    no ``pending`` rows for events already flipped, so it claims nothing.

    Args:
        session: Database session for the operation.
        now: The reference time; events with ``starts_at <= now`` are due.
        limit: Maximum events to claim per tick (default 50).

    Returns:
        The ids of the events this worker claimed.
    """
    batch_ids = (
        session.execute(
            select(CalendarEvent.id)
            .where(
                CalendarEvent.status == CalendarEventStatus.PENDING,
                CalendarEvent.starts_at <= now,
            )
            .order_by(CalendarEvent.starts_at)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    if not batch_ids:
        return []
    claimed = (
        session.execute(
            update(CalendarEvent)
            .where(
                CalendarEvent.id.in_(batch_ids),
                CalendarEvent.status == CalendarEventStatus.PENDING,
                CalendarEvent.starts_at <= now,
            )
            .values(status=CalendarEventStatus.SENT)
            .returning(CalendarEvent.id)
        )
        .scalars()
        .all()
    )
    session.commit()
    if len(claimed) < len(batch_ids):
        logger.warning(
            "claim conflict: claimed %d of %d due event(s); a concurrent worker won the rest",
            len(claimed),
            len(batch_ids),
        )
    return list(claimed)


def process_event(session: Session, event_id: uuid.UUID, sender: SmsSender) -> None:
    """Deliver one claimed event to its recipients and finalize it.

    Recipients come from the parent notification when it still exists; an
    event whose notification was deleted (``notification_id`` is NULL) has
    no recipients and finalizes as ``sent`` vacuously. The SMS body is the
    event's own title/description.

    Every recipient's outcome is logged individually. All recipients
    delivered (or none) finalizes the event as ``sent`` with ``sent_at``;
    any failure finalizes it as ``failed`` with a per-recipient error
    summary.

    Args:
        session: Database session for the operation.
        event_id: The claimed event to deliver.
        sender: The SMS sender to deliver through.
    """
    event = session.get(CalendarEvent, event_id)
    if event is None:
        logger.warning("claimed event %s vanished before delivery; skipping", event_id)
        return

    parent: Notification | None = None
    if event.notification_id is not None:
        parent = session.get(Notification, event.notification_id)
    recipients = list(parent.recipients) if parent is not None else []

    body = _compose_body(event)
    failures: list[str] = []
    for recipient in recipients:
        result = sender.send(recipient.phone_e164, body)
        if result.ok:
            logger.info(
                "SMS delivered: event=%s to=%s provider_message_id=%s",
                event_id,
                recipient.phone_e164,
                result.provider_message_id,
            )
        else:
            failures.append(f"{recipient.phone_e164}: {result.error}")
            logger.warning(
                "SMS failed: event=%s to=%s error=%s",
                event_id,
                recipient.phone_e164,
                result.error,
            )

    if failures:
        session.execute(
            update(CalendarEvent)
            .where(CalendarEvent.id == event_id)
            .values(
                status=CalendarEventStatus.FAILED,
                error="; ".join(failures),
                sent_at=None,
            )
        )
        logger.error("event %s marked failed: %s", event_id, "; ".join(failures))
    else:
        session.execute(
            update(CalendarEvent)
            .where(CalendarEvent.id == event_id)
            .values(sent_at=datetime.now(UTC))
        )
        logger.info("event %s marked sent (recipients=%d)", event_id, len(recipients))
    session.commit()


def process_due_events(session: Session, sender: SmsSender) -> int:
    """Claim the due batch and deliver every claimed event.

    This is the full work of one poll tick; the loop in :func:`main` is a
    thin wrapper around it.

    Args:
        session: Database session for the operation.
        sender: The SMS sender to deliver through.

    Returns:
        The number of events claimed and delivered.
    """
    claimed = claim_due_events(session, datetime.now(UTC))
    logger.info("poll tick: %d due event(s) claimed", len(claimed))
    for event_id in claimed:
        process_event(session, event_id, sender)
    return len(claimed)


def _run_poll_loop(stop_event: threading.Event, poll_seconds: float, sender: SmsSender) -> None:
    """Run poll ticks until ``stop_event`` is set.

    Each tick gets a fresh session and does both due-sets: notification
    events first, then due topics. The in-flight batch is always finished
    (every claimed event finalized to ``sent`` or ``failed``, every claimed
    topic run) before the loop exits, so a stop never leaves work in a
    non-terminal state.

    Args:
        stop_event: Set to request a graceful stop.
        poll_seconds: Seconds to sleep between ticks.
        sender: The SMS sender to deliver through.
    """
    while not stop_event.is_set():
        session = SessionLocal()
        try:
            process_due_events(session, sender)
            process_due_topics(session)
        finally:
            session.close()
        stop_event.wait(poll_seconds)


def _make_stop_handler(stop_event: threading.Event) -> Callable[[int, FrameType | None], None]:
    """Return a signal handler that requests a graceful stop.

    Args:
        stop_event: The event the handler sets.

    Returns:
        A handler suitable for ``signal.signal``.
    """

    def _handler(signum: int, frame: FrameType | None) -> None:
        logger.info("received signal %s; finishing in-flight batch then stopping", signum)
        stop_event.set()

    return _handler


def main() -> None:
    """Run the worker poll loop until SIGTERM or SIGINT.

    Installs graceful-shutdown handlers, then ticks
    :func:`process_due_events` and :func:`process_due_topics` every
    ``WORKER_POLL_SECONDS``. On a signal, the in-flight batch is finalized
    before the process exits.
    """
    configure_logging()
    settings = get_settings()
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, _make_stop_handler(stop_event))
    signal.signal(signal.SIGINT, _make_stop_handler(stop_event))
    sender = get_sms_sender()
    logger.info(
        "worker starting (poll_seconds=%s, sms_provider=%s, search_provider=%s)",
        settings.worker_poll_seconds,
        settings.sms_provider,
        settings.search_provider,
    )
    try:
        _run_poll_loop(stop_event, settings.worker_poll_seconds, sender)
    finally:
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
