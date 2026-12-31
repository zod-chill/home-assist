"""Pydantic schemas for the shopping-list endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.notifications import PhoneE164


class ShoppingListItemRead(BaseModel):
    """One shopping-list item as returned by the API."""

    id: UUID
    name: str
    quantity: float | None
    unit: str | None
    done: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ShoppingListItemCreate(BaseModel):
    """Request body for ``POST /shopping-list/items``.

    Quantities are user-supplied: they must be non-negative and are stored
    rounded to 2 decimal places by the service.
    """

    name: str = Field(min_length=1)
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = None


class ShoppingListItemUpdate(BaseModel):
    """Request body for ``PATCH /shopping-list/items/{id}``; partial.

    Quantities are user-supplied: they must be non-negative and are stored
    rounded to 2 decimal places by the service.
    """

    name: str | None = None
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = None
    done: bool | None = None


class ShoppingListBulkDelete(BaseModel):
    """Request body for ``DELETE /shopping-list/items``."""

    ids: list[UUID] = Field(min_length=1)


class ShoppingListBulkDeleteResult(BaseModel):
    """Outcome of a bulk delete."""

    deleted: int


class AddRecipeIngredients(BaseModel):
    """Request body for ``POST /shopping-list/add-recipe-ingredients``."""

    recipe_id: UUID
    servings: int = Field(ge=1)


class ShoppingListSmsCreate(BaseModel):
    """Request body for ``POST /shopping-list/sms``."""

    phone: PhoneE164


class ShoppingListSmsResult(BaseModel):
    """Outcome of an SMS of the remaining shopping list."""

    sent: bool
    recipient: str
    body: str
    error: str | None
