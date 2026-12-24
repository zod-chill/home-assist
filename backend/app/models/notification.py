"""Notification model — a scheduled household reminder with optional recurrence."""

import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.calendar_event import CalendarEvent
    from app.models.notification_recipient import NotificationRecipient


class Recurrence(str, enum.Enum):
    """Recurrence rule applied to a notification's schedule.

    Attributes:
        NONE: One-off notification.
        DAILY: Recurs every day until ``end_date``.
        WEEKLY: Recurs every week until ``end_date``.
        MONTHLY: Recurs every month until ``end_date``.
    """

    NONE = "none"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class Notification(Base):
    """A household notification scheduled for a point in time.

    ``description`` feeds the SMS body. Recurring notifications are bound
    by ``end_date``; the worker expands them into ``CalendarEvent`` rows.

    Attributes:
        id: Primary key.
        title: Short display title.
        description: Detail text; feeds the SMS body.
        scheduled_at: When the notification is due (UTC).
        recurrence: Recurrence rule; ``none`` for one-off notifications.
        end_date: Inclusive bound for recurring notifications.
        created_by: Person who created the notification, if any.
        created_at: Row creation timestamp (UTC).
    """

    __tablename__ = "notification"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recurrence: Mapped[Recurrence] = mapped_column(
        Enum(Recurrence, name="recurrence", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=Recurrence.NONE,
    )
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("person.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    recipients: Mapped[list["NotificationRecipient"]] = relationship(
        back_populates="notification", passive_deletes=True
    )
    events: Mapped[list["CalendarEvent"]] = relationship(
        back_populates="notification", passive_deletes=True
    )
