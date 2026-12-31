"""Recipe routes.

Thin HTTP layer over ``app.services.recipe_service``: request/response
validation, status codes, and OpenAPI examples. All business logic lives in
the service.
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.errors import error_response
from app.core.db import get_db
from app.schemas.recipes import RecipeFromUrlCreate, RecipeRead, RecipeUpdate
from app.services.recipe_service import (
    RecipeServiceError,
    create_recipe_from_url,
    delete_recipe,
    get_recipe,
    get_recipe_image,
    list_recipes,
    update_recipe,
)

recipes_router = APIRouter(tags=["recipes"])

Db = Annotated[Session, Depends(get_db)]

# --- OpenAPI examples (household data) -----------------------------------------

_EXAMPLE_RECIPE_ID = "3f2b8c1a-9d4e-4f6b-a1c2-5e7d8b9c0a1b"
_EXAMPLE_INGREDIENT_ID = "8a1b2c3d-4e5f-4a6b-8c9d-0e1f2a3b4c5d"

_RECIPE_READ_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_RECIPE_ID,
    "title": "Weeknight Chicken Stir-Fry",
    "source_url": "https://example.com/recipes/chicken-stir-fry",
    "servings": 4,
    "directions": "Heat oil in a large skillet.\nBrown the chicken.\nAdd vegetables and sauce.",
    "created_at": "2026-12-26T18:00:00+00:00",
    "updated_at": "2026-12-26T18:00:00+00:00",
    "has_image": True,
    "ingredients": [
        {
            "id": _EXAMPLE_INGREDIENT_ID,
            "recipe_id": _EXAMPLE_RECIPE_ID,
            "name": "chicken breast",
            "quantity": 1.75,
            "unit": "lb",
        }
    ],
}

_VALIDATION_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "validation-error",
    "message": "Invalid request body.",
    "details": {"errors": ["url: string too short"]},
}

_NOT_FOUND_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "not-found",
    "message": "Recipe not found.",
    "details": {"recipe_id": _EXAMPLE_RECIPE_ID},
}

_UPSTREAM_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "upstream-error",
    "message": "LLM returned malformed recipe JSON.",
    "details": {"stage": "llm", "url": "https://example.com/recipes/chicken-stir-fry"},
}

_IMAGE_NOT_FOUND_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "image-not-found",
    "message": "Recipe has no stored image.",
    "details": {"recipe_id": _EXAMPLE_RECIPE_ID},
}


def _service_error_response(exc: RecipeServiceError):
    """Serialize a service error into the standard error body.

    Args:
        exc: The service error raised by the recipe service.

    Returns:
        A JSON response carrying the standard error body.
    """
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


@recipes_router.post(
    "/recipes/from-url",
    status_code=status.HTTP_201_CREATED,
    response_model=RecipeRead,
    summary="Create a recipe from a URL",
    description=(
        "Fetch the page, extract the recipe with the LLM, and persist it. "
        "Nothing is persisted when the fetch or the LLM call fails. The "
        "page's ``og:image`` is fetched best-effort on the same pass; image "
        "failures never fail ingestion."
    ),
    responses={
        201: {
            "description": "Recipe created.",
            "content": {"application/json": {"example": _RECIPE_READ_EXAMPLE}},
        },
        422: {
            "description": "Invalid URL.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
        502: {
            "description": "Page fetch or LLM extraction failed.",
            "content": {"application/json": {"example": _UPSTREAM_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {"url": "https://example.com/recipes/chicken-stir-fry"}
                }
            }
        }
    },
)
def create_recipe_from_url_endpoint(payload: RecipeFromUrlCreate, db: Db) -> RecipeRead:
    """Extract a recipe from a URL and persist it."""
    try:
        return create_recipe_from_url(db, payload.url)
    except RecipeServiceError as exc:
        return _service_error_response(exc)


@recipes_router.get(
    "/recipes",
    response_model=list[RecipeRead],
    summary="List recipes",
    description="List all recipes, newest first.",
    responses={
        200: {
            "description": "All recipes.",
            "content": {"application/json": {"example": [_RECIPE_READ_EXAMPLE]}},
        }
    },
)
def list_recipes_endpoint(db: Db) -> list[RecipeRead]:
    """List all recipes, newest first."""
    return list_recipes(db)


@recipes_router.get(
    "/recipes/{recipe_id}",
    response_model=RecipeRead,
    summary="Get a recipe",
    description="Fetch a single recipe with its ingredients.",
    responses={
        200: {
            "description": "The recipe.",
            "content": {"application/json": {"example": _RECIPE_READ_EXAMPLE}},
        },
        404: {
            "description": "Recipe not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
)
def get_recipe_endpoint(recipe_id: UUID, db: Db) -> RecipeRead:
    """Fetch a single recipe."""
    try:
        return get_recipe(db, str(recipe_id))
    except RecipeServiceError as exc:
        return _service_error_response(exc)


@recipes_router.get(
    "/recipes/{recipe_id}/image",
    summary="Get a recipe's image",
    description=(
        "Serve the recipe's stored image bytes with the Content-Type "
        "captured at ingestion. Returns 404 when the recipe is unknown "
        "(``not-found``) or when it has no stored image (``image-not-found``)."
    ),
    responses={
        200: {
            "description": "The image bytes.",
            "content": {"image/jpeg": {"example": "<image bytes>"}},
        },
        404: {
            "description": "Recipe unknown or has no stored image.",
            "content": {
                "application/json": {
                    "examples": {
                        "not-found": {"value": _NOT_FOUND_ERROR_EXAMPLE},
                        "image-not-found": {"value": _IMAGE_NOT_FOUND_ERROR_EXAMPLE},
                    }
                }
            },
        },
    },
)
def get_recipe_image_endpoint(recipe_id: UUID, db: Db) -> Response:
    """Serve a recipe's stored image bytes."""
    try:
        image, content_type = get_recipe_image(db, str(recipe_id))
    except RecipeServiceError as exc:
        return _service_error_response(exc)
    return Response(content=image, media_type=content_type or "application/octet-stream")


@recipes_router.patch(
    "/recipes/{recipe_id}",
    response_model=RecipeRead,
    summary="Update a recipe",
    description=(
        "Partially update a recipe. ``ingredients``, when present, replaces "
        "the whole ingredient set."
    ),
    responses={
        200: {
            "description": "The updated recipe.",
            "content": {"application/json": {"example": _RECIPE_READ_EXAMPLE}},
        },
        404: {
            "description": "Recipe not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "title": "Weeknight Chicken Stir-Fry",
                        "servings": 2,
                        "ingredients": [
                            {"name": "chicken breast", "quantity": 1.0, "unit": "lb"},
                            {"name": "broccoli", "quantity": 1.0, "unit": "lb"},
                        ],
                    }
                }
            }
        }
    },
)
def update_recipe_endpoint(recipe_id: UUID, changes: RecipeUpdate, db: Db) -> RecipeRead:
    """Apply a partial update to a recipe."""
    try:
        return update_recipe(db, str(recipe_id), changes.model_dump(exclude_unset=True))
    except RecipeServiceError as exc:
        return _service_error_response(exc)


@recipes_router.delete(
    "/recipes/{recipe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a recipe",
    description="Delete a recipe; its ingredients are deleted with it.",
    responses={
        204: {
            "description": "Recipe deleted.",
            "content": {"application/json": {"example": {}}},
        },
        404: {
            "description": "Recipe not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def delete_recipe_endpoint(recipe_id: UUID, db: Db) -> None:
    """Delete a recipe and cascade its ingredients."""
    try:
        delete_recipe(db, str(recipe_id))
    except RecipeServiceError as exc:
        return _service_error_response(exc)
