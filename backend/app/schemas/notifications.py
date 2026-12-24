"""Pydantic schemas for the notification, calendar, and people endpoints."""

from datetime import date, datetime
from typing import Annotated, Self
from uuid import UUID

import phonenumbers
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.models.calendar_event import CalendarEventKind, CalendarEventStatus
from app.models.notification import Recurrence


def _validate_phone_e164(value: str) -> str:
    """Validate a phone number and return it in canonical E.164 form.

    Args:
        value: Raw input; must be a parseable phone number string.

    Returns:
        The number in E.164 form, e.g. ``+12015550123``.

    Raises:
        ValueError: If the value does not parse or is not a valid phone number.
    """
    try:
        parsed = phonenumbers.parse(str(value).strip(), None)
    except (phonenumbers.NumberParseException, ValueError) as exc:
        raise ValueError(f"not a parseable phone number: {exc}") from exc
    if not phonenumbers.is_valid_number(parsed):
        raise ValueError(f"not a valid phone number: {value!r}") from None
    return f"+{parsed.country_code}{parsed.national_number}"


PhoneE164 = Annotated[str, BeforeValidator(_validate_phone_e164)]


class NotificationCreate(BaseModel):
    """Request body for creating a notification.

    Attributes:
        title: Short display title.
        description: Detail text; becomes the SMS body, so it is required.
        scheduled_at: When the first occurrence is due (UTC).
        recurrence: Recurrence rule; ``none`` for one-off notifications.
        end_date: Inclusive end of a recurring schedule; required when
            ``recurrence`` is not ``none``.
        recipients: Non-empty list of E.164 phone numbers.
    """

    title: str = Field(min_length=1, max_length=200, examples=["Water the plants"])
    description: str = Field(
        min_length=1,
        max_length=2000,
        examples=["Water the plants in the living room."],
    )
    scheduled_at: datetime = Field(examples=["2026-12-25T09:00:00Z"])
    recurrence: Recurrence = Field(default=Recurrence.NONE)
    end_date: date | None = Field(default=None, examples=["2027-01-29"])
    recipients: list[PhoneE164] = Field(min_length=1, examples=[["+12015550123", "+12025550123"]])

    @model_validator(mode="after")
    def _check_end_date(self) -> Self:
        """Ensure ``end_date`` is present and sane for the given recurrence.

        Returns:
            The validated model instance.

        Raises:
            ValueError: If a recurring schedule lacks ``end_date`` or if
                ``end_date`` precedes the ``scheduled_at`` date.
        """
        if self.recurrence != Recurrence.NONE and self.end_date is None:
            raise ValueError("end_date is required when recurrence is not 'none'")
        if self.end_date is not None and self.end_date < self.scheduled_at.date():
            raise ValueError("end_date must be on or after the scheduled_at date")
        return self


class NotificationUpdate(BaseModel):
    """Partial update body for a notification.

    Only the fields present in the request are applied. Changing
    ``scheduled_at``, ``recurrence``, ``end_date``, or ``recipients``
    regenerates the notification's future pending events.

    Attributes:
        title: Replacement display title.
        description: Replacement detail text.
        scheduled_at: Replacement first-occurrence time (UTC).
        recurrence: Replacement recurrence rule.
        end_date: Replacement inclusive end date (``null`` clears it).
        recipients: Replacement recipient list.
    """

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    scheduled_at: datetime | None = None
    recurrence: Recurrence | None = None
    end_date: date | None = None
    recipients: list[PhoneE164] | None = Field(default=None, min_length=1)


class NotificationRead(BaseModel):
    """A notification with its recipients and upcoming occurrences.

    Attributes:
        id: Notification id.
        title: Display title.
        description: Detail text (SMS body).
        scheduled_at: First-occurrence time (UTC).
        recurrence: Recurrence rule.
        end_date: Inclusive end of a recurring schedule, if any.
        created_by: Person who created the notification, if any.
        created_at: Row creation timestamp (UTC).
        recipients: E.164 phone numbers that receive this notification.
        next_occurrences: Up to five pending occurrence times after now,
            in ascending order.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    scheduled_at: datetime
    recurrence: Recurrence
    end_date: date | None
    created_by: UUID | None
    created_at: datetime
    recipients: list[str]
    next_occurrences: list[datetime]


class NotificationCreated(NotificationRead):
    """Response for ``POST /notifications``: the created notification plus
    how many pending events the expansion produced.

    Attributes:
        occurrence_count: Number of pending events created by the expansion.
    """

    occurrence_count: int


class CalendarEventRead(BaseModel):
    """A single calendar occurrence as returned by ``GET /calendar``.

    Attributes:
        id: Event id.
        kind: ``notification`` or ``personal``.
        title: Display title.
        description: Optional detail text.
        starts_at: When the event is due (UTC).
        ends_at: Optional end time (UTC).
        notification_id: Source notification, if any.
        status: Delivery status.
        sent_at: When delivery completed, if ``sent``.
        error: Failure reason, if ``failed``.
        color: Accent color of the person who created the source
            notification; ``null`` for personal events or unknown creators.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: CalendarEventKind
    title: str
    description: str | None
    starts_at: datetime
    ends_at: datetime | None
    notification_id: UUID | None
    status: CalendarEventStatus
    sent_at: datetime | None
    error: str | None
    color: str | None = None


class PersonRead(BaseModel):
    """A household person as returned by ``GET /people``.

    Attributes:
        id: Person id.
        name: Display name.
        color: Accent color from the Timber theme.
        is_active: Whether the person is an active household member.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    color: str
    is_active: bool
