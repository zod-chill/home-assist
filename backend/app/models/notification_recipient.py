"""NotificationRecipient model — one phone number that receives a notification."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.notification import Notification


class NotificationRecipient(Base):
    """A recipient phone number (E.164) attached to a notification.

    A notification has many recipients; the pair (notification, phone) is
    unique so the same number is never sent the same notification twice.

    Attributes:
        id: Primary key.
        notification_id: Owning notification; deleted with it (cascade).
        phone_e164: Recipient phone number in E.164 form, e.g. ``+15551234567``.
    """

    __tablename__ = "notification_recipient"
    __table_args__ = (
        UniqueConstraint(
            "notification_id", "phone_e164", name="uq_notification_recipient_notification_phone"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notification.id", ondelete="CASCADE"), nullable=False
    )
    phone_e164: Mapped[str] = mapped_column(String, nullable=False)

    notification: Mapped["Notification"] = relationship(back_populates="recipients")
