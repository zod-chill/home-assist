"""Pydantic schemas for the recipe endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RecipeIngredientRead(BaseModel):
    """One ingredient line of a recipe as returned by the API."""

    id: UUID
    recipe_id: UUID
    name: str
    quantity: float | None
    unit: str | None

    model_config = ConfigDict(from_attributes=True)


class RecipeRead(BaseModel):
    """A recipe as returned by the API."""

    id: UUID
    title: str
    source_url: str | None
    servings: int | None
    directions: str
    created_at: datetime
    updated_at: datetime
    has_image: bool = Field(
        default=False,
        description="Whether this recipe has stored image bytes.",
    )
    ingredients: list[RecipeIngredientRead]

    model_config = ConfigDict(from_attributes=True)


class RecipeFromUrlCreate(BaseModel):
    """Request body for ``POST /recipes/from-url``."""

    url: str = Field(min_length=1)


class RecipeIngredientUpdate(BaseModel):
    """One ingredient line in a recipe update."""

    name: str
    quantity: float | None = None
    unit: str | None = None


class RecipeUpdate(BaseModel):
    """Request body for ``PATCH /recipes/{id}``; only present fields change.

    ``ingredients``, when present, replaces the whole ingredient set.
    """

    title: str | None = None
    servings: int | None = None
    directions: str | None = None
    ingredients: list[RecipeIngredientUpdate] | None = None
