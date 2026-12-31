"""Shopping list item model — the single shared grocery list."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ShoppingListItem(Base):
    """One line on the shared shopping list.

    The list is a single shared list with no grouping: rows are ordered by
    ``created_at`` and matched by normalized name. ``quantity``/``unit`` are
    nullable together for free-form lines like "salt to taste".

    Attributes:
        id: Primary key.
        name: Ingredient name as written when the line was added.
        quantity: Numeric amount in ``unit``; ``None`` when free-form.
        unit: Unit token (``lb``, ``cup``, ``each``, ...), if any.
        done: Whether the item has been picked up.
        created_at: Row creation timestamp (UTC); defines list order.
    """

    __tablename__ = "shopping_list_item"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
