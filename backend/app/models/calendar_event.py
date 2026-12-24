"""CalendarEvent model — a single scheduled occurrence awaiting delivery.

The ``(status, starts_at)`` index is the worker's poll path: the background
worker selects ``pending`` events ordered by ``starts_at`` (task 08).
"""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.notification import Notification


class CalendarEventKind(enum.StrEnum):
    """Origin of a calendar event.

    Attributes:
        NOTIFICATION: Expanded from a notification.
        PERSONAL: A personal calendar entry with no notification.
    """

    NOTIFICATION = "notification"
    PERSONAL = "personal"


class CalendarEventStatus(enum.StrEnum):
    """Delivery status of a calendar event (the worker's queue contract).

    Attributes:
        PENDING: Not yet delivered.
        SENT: Delivered successfully.
        FAILED: Delivery attempted and failed; ``error`` holds the reason.
    """

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class CalendarEvent(Base):
    """A single scheduled occurrence, one per delivery.

    Attributes:
        id: Primary key.
        kind: Whether the event came from a notification or is personal.
        title: Short display title.
        description: Optional detail text.
        starts_at: When the event is due (UTC).
        ends_at: Optional end time (UTC).
        notification_id: Source notification, if any; deleted with it.
        status: Delivery status; the worker polls on this column.
        sent_at: When delivery completed (UTC), if ``sent``.
        error: Failure reason, if ``failed``.
    """

    __tablename__ = "calendar_event"
    __table_args__ = (Index("ix_calendar_event_status_starts_at", "status", "starts_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[CalendarEventKind] = mapped_column(
        Enum(
            CalendarEventKind,
            name="calendar_event_kind",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notification.id", ondelete="CASCADE"), nullable=True
    )
    status: Mapped[CalendarEventStatus] = mapped_column(
        Enum(
            CalendarEventStatus,
            name="calendar_event_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=CalendarEventStatus.PENDING,
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    notification: Mapped["Notification | None"] = relationship(back_populates="events")
