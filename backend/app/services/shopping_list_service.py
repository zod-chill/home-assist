"""Shopping-list business logic.

Owns the single shared shopping list: item CRUD, the done toggle, the
scale-and-merge of recipe ingredients (task 13 merge engine), and the SMS
of the remaining (unchecked) list. Routes stay thin and delegate here.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.recipe import Recipe
from app.models.shopping_list_item import ShoppingListItem
from app.schemas.shopping_list import ShoppingListItemRead, ShoppingListSmsResult
from app.services.ingredient_merge import (
    format_list_item,
    merge_ingredient,
    scale_ingredient,
)
from app.services.sms import get_sms_sender


class ShoppingListServiceError(Exception):
    """Base class for shopping-list service errors.

    Carries the HTTP status code, error code, message, and details used to
    build the standard ``{code, message, details}`` error body.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class ShoppingListItemNotFoundError(ShoppingListServiceError):
    """Raised when a shopping-list item id does not exist (404)."""

    def __init__(self, item_id: str):
        super().__init__(
            404, "not-found", f"shopping-list item not found: {item_id}", {"item_id": item_id}
        )


class RecipeNotFoundError(ShoppingListServiceError):
    """Raised when a recipe id does not exist (404)."""

    def __init__(self, recipe_id: str):
        super().__init__(
            404, "not-found", f"recipe not found: {recipe_id}", {"recipe_id": recipe_id}
        )


def list_items(db: Session) -> list[ShoppingListItemRead]:
    """List the whole shopping list, oldest first.

    Args:
        db: The database session.

    Returns:
        All items ordered by ``created_at`` ascending.
    """
    items = db.scalars(select(ShoppingListItem).order_by(ShoppingListItem.created_at.asc())).all()
    return [_to_read(item) for item in items]


def _normalize_quantity(quantity: float | None) -> float | None:
    """Round a user-supplied quantity to 2 decimal places before storing.

    ``None`` (free-form lines) passes through unchanged. Only user input
    via add/update is rounded; the merge engine and recipe scaling keep
    their plain float math (task 13 Decision).

    Args:
        quantity: The user-supplied quantity, or ``None``.

    Returns:
        The quantity rounded to 2 decimals, or ``None``.
    """
    if quantity is None:
        return None
    return round(quantity, 2)


def add_item(db: Session, payload: dict[str, Any]) -> ShoppingListItemRead:
    """Add one item to the shared list.

    Args:
        db: The database session.
        payload: Item fields (``name``, optional ``quantity``/``unit``).

    Returns:
        The new item as :class:`ShoppingListItemRead`.
    """
    item = ShoppingListItem(
        name=payload["name"],
        quantity=_normalize_quantity(payload.get("quantity")),
        unit=payload.get("unit"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_read(item)


def update_item(db: Session, item_id: str, changes: dict[str, Any]) -> ShoppingListItemRead:
    """Partially update one item.

    Args:
        db: The database session.
        item_id: The item UUID as a string.
        changes: Fields to apply (only keys present are changed).

    Returns:
        The updated item as :class:`ShoppingListItemRead`.

    Raises:
        ShoppingListItemNotFoundError: If no item has that id (404).
    """
    item = db.get(ShoppingListItem, item_id)
    if item is None:
        raise ShoppingListItemNotFoundError(item_id)
    for field in ("name", "quantity", "unit", "done"):
        if field in changes:
            value = changes[field]
            if field == "quantity":
                value = _normalize_quantity(value)
            setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return _to_read(item)


def delete_items(db: Session, item_ids: list[str]) -> int:
    """Delete the listed items in one go; unknown ids are ignored.

    Args:
        db: The database session.
        item_ids: The item UUIDs as strings.

    Returns:
        The number of items actually deleted.
    """
    items = db.scalars(select(ShoppingListItem).where(ShoppingListItem.id.in_(item_ids))).all()
    for item in items:
        db.delete(item)
    db.commit()
    return len(items)


def delete_item(db: Session, item_id: str) -> None:
    """Delete one item from the list.

    Args:
        db: The database session.
        item_id: The item UUID as a string.

    Raises:
        ShoppingListItemNotFoundError: If no item has that id (404).
    """
    item = db.get(ShoppingListItem, item_id)
    if item is None:
        raise ShoppingListItemNotFoundError(item_id)
    db.delete(item)
    db.commit()


def toggle_done(db: Session, item_id: str) -> ShoppingListItemRead:
    """Flip the ``done`` flag of one item.

    Args:
        db: The database session.
        item_id: The item UUID as a string.

    Returns:
        The item with ``done`` flipped, as :class:`ShoppingListItemRead`.

    Raises:
        ShoppingListItemNotFoundError: If no item has that id (404).
    """
    item = db.get(ShoppingListItem, item_id)
    if item is None:
        raise ShoppingListItemNotFoundError(item_id)
    item.done = not item.done
    db.commit()
    db.refresh(item)
    return _to_read(item)


def add_recipe_ingredients(
    db: Session, recipe_id: str, servings: int
) -> list[ShoppingListItemRead]:
    """Scale a recipe's ingredients to ``servings`` and merge them in.

    The factor is ``servings / recipe.servings`` (1.0 when the recipe has
    no servings or zero). Quantities are scaled with plain float math and
    no rounding, then fed to the merge engine over the existing rows.

    Args:
        db: The database session.
        recipe_id: The recipe UUID as a string.
        servings: The target number of servings (>= 1).

    Returns:
        The full updated list as :class:`ShoppingListItemRead`.

    Raises:
        RecipeNotFoundError: If no recipe has that id (404).
    """
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise RecipeNotFoundError(recipe_id)
    factor = servings / recipe.servings if recipe.servings else 1.0
    existing_items = rows_to_items(db)
    rows: list[dict[str, Any]] = [
        {
            "_id": item.id,
            "name": item.name,
            "quantity": item.quantity,
            "unit": item.unit,
            "done": item.done,
        }
        for item in existing_items
    ]
    for ingredient in recipe.ingredients:
        merge_ingredient(
            rows,
            ingredient.name,
            scale_ingredient(ingredient.quantity, factor),
            ingredient.unit,
        )
    by_id = {item.id: item for item in existing_items}
    for row in rows:
        row_id = row.get("_id")
        item = by_id.get(row_id) if row_id is not None else None
        if item is None:
            db.add(
                ShoppingListItem(
                    name=row["name"],
                    quantity=row["quantity"],
                    unit=row["unit"],
                    done=row["done"],
                )
            )
        else:
            item.name = row["name"]
            item.quantity = row["quantity"]
            item.unit = row["unit"]
    db.commit()
    return list_items(db)


def rows_to_items(db: Session) -> list[ShoppingListItem]:
    """Load all shopping-list items ordered by creation time.

    Args:
        db: The database session.

    Returns:
        The items, oldest first.
    """
    query = select(ShoppingListItem).order_by(ShoppingListItem.created_at.asc())
    return list(db.scalars(query).all())


def sms_remaining_list(db: Session, phone: str) -> ShoppingListSmsResult:
    """SMS the unchecked items to a phone number.

    Builds the body as one :func:`format_list_item` line per unchecked
    item joined with newlines (no header) and sends it through the
    configured sender, which never raises.

    Args:
        db: The database session.
        phone: The recipient in E.164 form.

    Returns:
        The send outcome: ``sent``, ``recipient``, ``body``, ``error``.
    """
    items = db.scalars(
        select(ShoppingListItem)
        .where(ShoppingListItem.done.is_(False))
        .order_by(ShoppingListItem.created_at.asc())
    ).all()
    body = "\n".join(format_list_item(item.name, item.quantity, item.unit) for item in items)
    result = get_sms_sender().send(phone, body)
    return ShoppingListSmsResult(
        sent=result.ok,
        recipient=phone,
        body=body,
        error=result.error,
    )


def _to_read(item: ShoppingListItem) -> ShoppingListItemRead:
    """Convert a ShoppingListItem ORM object to its read schema.

    Args:
        item: The item to convert.

    Returns:
        The item as :class:`ShoppingListItemRead`.
    """
    return ShoppingListItemRead.model_validate(item)
