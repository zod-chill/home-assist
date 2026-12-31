"""Recipe models — a scraped recipe and its ingredient lines."""

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Recipe(Base):
    """A recipe, typically extracted from a web page by the LLM pipeline.

    ``directions`` stores the step-by-step instructions as plain text; the
    LLM returns them as an array of strings which the service joins with
    newlines before persisting. ``image`` stores the raw bytes of the
    source page's image (best-effort at ingestion; failures leave it NULL).

    Attributes:
        id: Primary key.
        title: Recipe title.
        source_url: Page the recipe was extracted from, if any.
        directions: Step-by-step instructions, one step per line.
        servings: Number of servings the recipe yields, if known.
        image: Raw image bytes of the source page image, if captured.
        image_content_type: Content-Type captured with the image bytes.
        created_at: Row creation timestamp (UTC).
        updated_at: Last-update timestamp (UTC), bumped on every write.
        ingredients: The recipe's ingredient lines.
    """

    __tablename__ = "recipe"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    directions: Mapped[str] = mapped_column(Text, nullable=False)
    servings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    image_content_type: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )

    @property
    def has_image(self) -> bool:
        """Whether this recipe has stored image bytes."""
        return self.image is not None


class RecipeIngredient(Base):
    """One ingredient line of a recipe.

    ``quantity`` and ``unit`` are nullable together: a free-form line
    ("salt to taste") carries ``quantity=None, unit=None``.

    Attributes:
        id: Primary key.
        recipe_id: Owning recipe; rows cascade on recipe delete.
        name: Ingredient name as written by the extractor.
        quantity: Numeric amount, in ``unit``; ``None`` when free-form.
        unit: Unit token (``lb``, ``cup``, ``each``, free-text), if any.
    """

    __tablename__ = "recipe_ingredient"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)

    recipe: Mapped["Recipe"] = relationship(back_populates="ingredients")
