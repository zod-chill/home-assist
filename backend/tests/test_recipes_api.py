"""API tests for the recipe endpoints.

Seeds recipes through the ORM with explicit timestamps and exercises the
frozen HTTP surface: list ordering, get/patch/delete, and the from-url
pipeline with mocked fetch/LLM stages.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.recipe import Recipe, RecipeIngredient
from app.services import recipe_service
from app.services.recipe_service import RecipeUpstreamError


@pytest.fixture()
def api_client(app, db_session):
    """Provide a TestClient whose ``get_db`` dependency is ``db_session``."""

    def _override_get_db() -> Session:
        return db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


def _seed_recipe(
    db: Session,
    title: str,
    minutes_ago: int,
    ingredients=None,
    image: bytes | None = None,
    image_content_type: str | None = None,
) -> Recipe:
    """Insert a recipe with an explicit ``created_at`` for deterministic order.

    Args:
        db: The database session.
        title: Recipe title.
        minutes_ago: How old the row should appear.
        ingredients: Optional ``(name, quantity, unit)`` tuples.
        image: Optional raw image bytes to store on the recipe.
        image_content_type: Content-Type captured with ``image``.

    Returns:
        The persisted recipe.
    """
    recipe = Recipe(
        title=title,
        source_url=None,
        directions="Step one.\nStep two.",
        servings=4,
        image=image,
        image_content_type=image_content_type,
        created_at=datetime.now(UTC) - timedelta(minutes=minutes_ago),
    )
    recipe.ingredients = [
        RecipeIngredient(name=name, quantity=quantity, unit=unit)
        for name, quantity, unit in (ingredients or [])
    ]
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return recipe


def test_list_recipes_orders_by_created_at_desc(api_client, db_session):
    """Newest recipe first."""
    old = _seed_recipe(db_session, "Old Recipe", minutes_ago=60)
    new = _seed_recipe(db_session, "New Recipe", minutes_ago=1)
    response = api_client.get("/api/v1/recipes")
    assert response.status_code == 200
    listed = response.json()
    assert [item["id"] for item in listed] == [str(new.id), str(old.id)]


def test_list_recipes_exposes_has_image_flag(api_client, db_session):
    """The list round-trips the bytea flag: true with a stored image, false without."""
    with_image = _seed_recipe(
        db_session,
        "With Image",
        minutes_ago=10,
        image=b"\x89PNG bytes",
        image_content_type="image/png",
    )
    without_image = _seed_recipe(db_session, "Without Image", minutes_ago=5)
    response = api_client.get("/api/v1/recipes")
    assert response.status_code == 200
    listed = {item["id"]: item for item in response.json()}
    assert listed[str(with_image.id)]["has_image"] is True
    assert listed[str(without_image.id)]["has_image"] is False


def test_get_recipe_returns_ingredients(api_client, db_session):
    """Single recipe fetch includes its ingredient lines."""
    recipe = _seed_recipe(
        db_session,
        "Stir-Fry",
        minutes_ago=5,
        ingredients=[("chicken breast", 1.75, "lb"), ("salt", None, None)],
    )
    response = api_client.get(f"/api/v1/recipes/{recipe.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Stir-Fry"
    assert body["has_image"] is False
    assert [(i["name"], i["quantity"], i["unit"]) for i in body["ingredients"]] == [
        ("chicken breast", 1.75, "lb"),
        ("salt", None, None),
    ]


def test_get_unknown_recipe_returns_404(api_client):
    """Unknown recipe id yields the standard not-found body."""
    response = api_client.get(f"/api/v1/recipes/{uuid.uuid4()}")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "not-found"


def test_get_recipe_image_returns_stored_bytes(api_client, db_session):
    """Stored image bytes are served with the captured Content-Type."""
    recipe = _seed_recipe(
        db_session,
        "Stir-Fry",
        minutes_ago=5,
        image=b"\xff\xd8\xff\xe0jpeg bytes",
        image_content_type="image/jpeg",
    )
    response = api_client.get(f"/api/v1/recipes/{recipe.id}/image")
    assert response.status_code == 200
    assert response.content == b"\xff\xd8\xff\xe0jpeg bytes"
    assert response.headers["content-type"] == "image/jpeg"
    body = api_client.get(f"/api/v1/recipes/{recipe.id}").json()
    assert body["has_image"] is True


def test_get_recipe_image_without_content_type_falls_back_to_octet_stream(api_client, db_session):
    """A stored image with no captured Content-Type serves as octet-stream."""
    recipe = _seed_recipe(db_session, "Stir-Fry", minutes_ago=5, image=b"\x89PNG bytes")
    response = api_client.get(f"/api/v1/recipes/{recipe.id}/image")
    assert response.status_code == 200
    assert response.content == b"\x89PNG bytes"
    assert response.headers["content-type"] == "application/octet-stream"


def test_get_recipe_image_without_image_returns_404(api_client, db_session):
    """A recipe with no stored image yields the image-not-found body."""
    recipe = _seed_recipe(db_session, "Stir-Fry", minutes_ago=5)
    response = api_client.get(f"/api/v1/recipes/{recipe.id}/image")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "image-not-found"
    assert body["details"]["recipe_id"] == str(recipe.id)


def test_get_image_unknown_recipe_returns_404(api_client):
    """Unknown recipe id on the image endpoint yields not-found."""
    response = api_client.get(f"/api/v1/recipes/{uuid.uuid4()}/image")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "not-found"


def test_patch_recipe_updates_title_and_servings(api_client, db_session):
    """Partial update changes only the given fields."""
    recipe = _seed_recipe(db_session, "Stir-Fry", minutes_ago=5)
    response = api_client.patch(f"/api/v1/recipes/{recipe.id}", json={"title": "New Title"})
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "New Title"
    assert body["servings"] == 4  # untouched


def test_patch_ingredients_replaces_the_whole_set(api_client, db_session):
    """Present ``ingredients`` replaces every existing ingredient line."""
    recipe = _seed_recipe(
        db_session,
        "Stir-Fry",
        minutes_ago=5,
        ingredients=[("chicken breast", 1.75, "lb"), ("salt", None, None)],
    )
    response = api_client.patch(
        f"/api/v1/recipes/{recipe.id}",
        json={"ingredients": [{"name": "broccoli", "quantity": 1.0, "unit": "lb"}]},
    )
    assert response.status_code == 200
    body = response.json()
    assert [(i["name"], i["quantity"], i["unit"]) for i in body["ingredients"]] == [
        ("broccoli", 1.0, "lb")
    ]


def test_patch_unknown_recipe_returns_404(api_client):
    """Unknown recipe id on PATCH yields not-found."""
    response = api_client.patch(f"/api/v1/recipes/{uuid.uuid4()}", json={"title": "X"})
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_delete_recipe_cascades_ingredients(api_client, db_session):
    """DELETE removes the recipe and its ingredient rows."""
    recipe = _seed_recipe(db_session, "Stir-Fry", minutes_ago=5, ingredients=[("salt", None, None)])
    recipe_id = recipe.id
    response = api_client.delete(f"/api/v1/recipes/{recipe_id}")
    assert response.status_code == 204
    assert db_session.get(Recipe, recipe_id) is None
    assert db_session.scalars(select(RecipeIngredient)).all() == []


def test_delete_unknown_recipe_returns_404(api_client):
    """Unknown recipe id on DELETE yields not-found."""
    response = api_client.delete(f"/api/v1/recipes/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_from_url_creates_recipe_201(api_client, db_session, monkeypatch):
    """Happy-path from-url persists the extracted recipe."""
    monkeypatch.setattr(
        recipe_service,
        "fetch_page",
        lambda url, settings: recipe_service.PageContent(text="page text", html="<html></html>"),
    )
    monkeypatch.setattr(
        recipe_service,
        "call_llm",
        lambda page_text, settings: {
            "title": "Stir-Fry",
            "servings": 4,
            "directions": ["Step one.", "Step two."],
            "ingredients": [{"name": "chicken breast", "quantity": 1.75, "unit": "lb"}],
        },
    )
    response = api_client.post("/api/v1/recipes/from-url", json={"url": "https://example.com/r"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Stir-Fry"
    assert body["source_url"] == "https://example.com/r"
    assert body["directions"] == "Step one.\nStep two."
    assert body["has_image"] is False  # the mocked page declares no og:image


def test_from_url_rejects_empty_url(api_client):
    """An empty url fails request validation with 422."""
    response = api_client.post("/api/v1/recipes/from-url", json={"url": ""})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation-error"


def test_from_url_llm_failure_returns_502_stage_llm(api_client, db_session, monkeypatch):
    """A stage-llm upstream error surfaces as 502 and persists nothing."""
    monkeypatch.setattr(
        recipe_service,
        "fetch_page",
        lambda url, settings: recipe_service.PageContent(text="page text", html="<html></html>"),
    )

    def _boom(page_text, settings):
        raise RecipeUpstreamError("llm", settings.llm_url, "LLM returned malformed recipe JSON")

    monkeypatch.setattr(recipe_service, "call_llm", _boom)
    response = api_client.post("/api/v1/recipes/from-url", json={"url": "https://example.com/r"})
    assert response.status_code == 502
    body = response.json()
    assert body["code"] == "upstream-error"
    assert body["details"]["stage"] == "llm"
    assert db_session.scalars(select(Recipe)).all() == []


def test_from_url_fetch_failure_returns_502_stage_fetch(api_client, monkeypatch):
    """A stage-fetch upstream error surfaces as 502."""

    def _boom(url, settings):
        raise RecipeUpstreamError("fetch", url, "page fetch failed")

    monkeypatch.setattr(recipe_service, "fetch_page", _boom)
    response = api_client.post("/api/v1/recipes/from-url", json={"url": "https://example.com/r"})
    assert response.status_code == 502
    body = response.json()
    assert body["code"] == "upstream-error"
    assert body["details"]["stage"] == "fetch"
