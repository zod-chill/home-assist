"""Person model — a household member who can create and receive notifications."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Person(Base):
    """A household person (e.g. Jared or Jordan).

    Attributes:
        id: Primary key.
        name: Unique display name.
        color: Hex accent color from the Timber theme (e.g. ``#9c6b15``).
        is_active: Whether the person is an active household member.
        created_at: Row creation timestamp (UTC).
    """

    __tablename__ = "person"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    color: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
