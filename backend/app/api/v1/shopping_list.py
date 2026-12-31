"""Shopping-list routes.

Thin HTTP layer over ``app.services.shopping_list_service``:
request/response validation, status codes, and OpenAPI examples. All
business logic lives in the service.
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.errors import error_response
from app.core.db import get_db
from app.schemas.shopping_list import (
    AddRecipeIngredients,
    ShoppingListBulkDelete,
    ShoppingListBulkDeleteResult,
    ShoppingListItemCreate,
    ShoppingListItemRead,
    ShoppingListItemUpdate,
    ShoppingListSmsCreate,
    ShoppingListSmsResult,
)
from app.services.shopping_list_service import (
    ShoppingListServiceError,
    add_item,
    add_recipe_ingredients,
    delete_item,
    delete_items,
    list_items,
    sms_remaining_list,
    toggle_done,
    update_item,
)

shopping_list_router = APIRouter(tags=["shopping-list"])

Db = Annotated[Session, Depends(get_db)]

# --- OpenAPI examples (household data) -----------------------------------------

_EXAMPLE_ITEM_ID = "5d6e7f8a-9b0c-4d1e-af23-4c5d6e7f8a9b"
_EXAMPLE_RECIPE_ID = "3f2b8c1a-9d4e-4f6b-a1c2-5e7d8b9c0a1b"

_ITEM_READ_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_ITEM_ID,
    "name": "chicken breast",
    "quantity": 3.0,
    "unit": "lb",
    "done": False,
    "created_at": "2026-12-26T18:00:00+00:00",
}

_LIST_EXAMPLE: list[dict[str, Any]] = [
    _ITEM_READ_EXAMPLE,
    {
        "id": "6e7f8a9b-0c1d-4e2f-b345-5d6e7f8a9b0c",
        "name": "onions",
        "quantity": 3.0,
        "unit": "each",
        "done": False,
        "created_at": "2026-12-26T18:05:00+00:00",
    },
]

_VALIDATION_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "validation-error",
    "message": "Invalid request body.",
    "details": {"errors": ["servings: input should be greater than or equal to 1"]},
}

_NOT_FOUND_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "not-found",
    "message": "Shopping-list item not found.",
    "details": {"item_id": _EXAMPLE_ITEM_ID},
}

_BULK_DELETE_REQUEST_EXAMPLE: dict[str, Any] = {
    "ids": [_EXAMPLE_ITEM_ID, "6e7f8a9b-0c1d-4e2f-b345-5d6e7f8a9b0c"]
}


def _service_error_response(exc: ShoppingListServiceError):
    """Serialize a service error into the standard error body.

    Args:
        exc: The service error raised by the shopping-list service.

    Returns:
        A JSON response carrying the standard error body.
    """
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


@shopping_list_router.get(
    "/shopping-list",
    response_model=list[ShoppingListItemRead],
    summary="List the shopping list",
    description="List the whole shared shopping list, oldest first.",
    responses={
        200: {
            "description": "The shopping list.",
            "content": {"application/json": {"example": _LIST_EXAMPLE}},
        }
    },
)
def list_items_endpoint(db: Db) -> list[ShoppingListItemRead]:
    """List the whole shared shopping list."""
    return list_items(db)


@shopping_list_router.post(
    "/shopping-list/items",
    status_code=status.HTTP_201_CREATED,
    response_model=ShoppingListItemRead,
    summary="Add a shopping-list item",
    description="Add one item to the shared shopping list.",
    responses={
        201: {
            "description": "Item added.",
            "content": {"application/json": {"example": _ITEM_READ_EXAMPLE}},
        },
        422: {
            "description": "Invalid item.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {"name": "chicken breast", "quantity": 1.75, "unit": "lb"}
                }
            }
        }
    },
)
def add_item_endpoint(payload: ShoppingListItemCreate, db: Db) -> ShoppingListItemRead:
    """Add one item to the shared shopping list."""
    return add_item(db, payload.model_dump())


@shopping_list_router.patch(
    "/shopping-list/items/{item_id}",
    response_model=ShoppingListItemRead,
    summary="Update a shopping-list item",
    description="Partially update one shopping-list item.",
    responses={
        200: {
            "description": "The updated item.",
            "content": {"application/json": {"example": _ITEM_READ_EXAMPLE}},
        },
        404: {
            "description": "Item not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {"application/json": {"example": {"quantity": 2.5, "done": False}}}
        }
    },
)
def update_item_endpoint(
    item_id: UUID, changes: ShoppingListItemUpdate, db: Db
) -> ShoppingListItemRead:
    """Apply a partial update to a shopping-list item."""
    try:
        return update_item(db, str(item_id), changes.model_dump(exclude_unset=True))
    except ShoppingListServiceError as exc:
        return _service_error_response(exc)


@shopping_list_router.delete(
    "/shopping-list/items",
    response_model=ShoppingListBulkDeleteResult,
    summary="Delete multiple shopping-list items",
    description=(
        "Delete the listed items in one request. Unknown ids are ignored; "
        "the response reports how many items were deleted."
    ),
    responses={
        200: {
            "description": "How many items were deleted.",
            "content": {"application/json": {"example": {"deleted": 2}}},
        },
        422: {
            "description": "Invalid request body (e.g. an empty ids list).",
            "content": {
                "application/json": {
                    "example": {
                        "code": "validation-error",
                        "message": "Request validation failed.",
                        "details": {"errors": ["ids: List should have at least 1 item"]},
                    }
                }
            },
        },
    },
    openapi_extra={
        "requestBody": {"content": {"application/json": {"example": _BULK_DELETE_REQUEST_EXAMPLE}}}
    },
)
def delete_items_endpoint(payload: ShoppingListBulkDelete, db: Db) -> ShoppingListBulkDeleteResult:
    """Delete the listed items; unknown ids are ignored."""
    deleted = delete_items(db, [str(item_id) for item_id in payload.ids])
    return ShoppingListBulkDeleteResult(deleted=deleted)


@shopping_list_router.delete(
    "/shopping-list/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a shopping-list item",
    description="Delete one item from the shared shopping list.",
    responses={
        204: {
            "description": "Item deleted.",
            "content": {"application/json": {"example": {}}},
        },
        404: {
            "description": "Item not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def delete_item_endpoint(item_id: UUID, db: Db) -> None:
    """Delete one item from the shared shopping list."""
    try:
        delete_item(db, str(item_id))
    except ShoppingListServiceError as exc:
        return _service_error_response(exc)


@shopping_list_router.post(
    "/shopping-list/items/{item_id}/done",
    response_model=ShoppingListItemRead,
    summary="Toggle an item's done flag",
    description="Flip the ``done`` flag of one shopping-list item.",
    responses={
        200: {
            "description": "The item with ``done`` flipped.",
            "content": {"application/json": {"example": _ITEM_READ_EXAMPLE}},
        },
        404: {
            "description": "Item not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def toggle_done_endpoint(item_id: UUID, db: Db) -> ShoppingListItemRead:
    """Flip the done flag of one shopping-list item."""
    try:
        return toggle_done(db, str(item_id))
    except ShoppingListServiceError as exc:
        return _service_error_response(exc)


@shopping_list_router.post(
    "/shopping-list/add-recipe-ingredients",
    response_model=list[ShoppingListItemRead],
    summary="Add a recipe's ingredients to the list",
    description=(
        "Scale the recipe's ingredients to ``servings`` and merge them into "
        "the shared list. Returns the full updated list."
    ),
    responses={
        200: {
            "description": "The full updated shopping list.",
            "content": {"application/json": {"example": _LIST_EXAMPLE}},
        },
        404: {
            "description": "Recipe not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
        422: {
            "description": "Invalid servings.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {"example": {"recipe_id": _EXAMPLE_RECIPE_ID, "servings": 2}}
            }
        }
    },
)
def add_recipe_ingredients_endpoint(
    payload: AddRecipeIngredients, db: Db
) -> list[ShoppingListItemRead]:
    """Scale and merge a recipe's ingredients into the shared list."""
    try:
        return add_recipe_ingredients(db, str(payload.recipe_id), payload.servings)
    except ShoppingListServiceError as exc:
        return _service_error_response(exc)


@shopping_list_router.post(
    "/shopping-list/sms",
    response_model=ShoppingListSmsResult,
    summary="SMS the remaining shopping list",
    description=(
        "SMS the unchecked items to a phone number, one line per item. Only "
        "unchecked items are sent."
    ),
    responses={
        200: {
            "description": "The send outcome.",
            "content": {
                "application/json": {
                    "example": {
                        "sent": True,
                        "recipient": "+12015550123",
                        "body": "3 lb chicken breast\n3 onions",
                        "error": None,
                    }
                }
            },
        },
        422: {
            "description": "Invalid phone number.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {"content": {"application/json": {"example": {"phone": "+12015550123"}}}}
    },
)
def sms_endpoint(payload: ShoppingListSmsCreate, db: Db) -> ShoppingListSmsResult:
    """SMS the unchecked shopping-list items."""
    return sms_remaining_list(db, payload.phone)
