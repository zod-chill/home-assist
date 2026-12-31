"""API tests for the shopping-list endpoints.

Seeds items with explicit ``created_at`` timestamps (the column default
``now()`` ties timestamps within one transaction) and exercises the frozen
HTTP surface: list ordering, item CRUD, the done toggle, the scale-and-merge
of recipe ingredients, and the SMS of the remaining list.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.recipe import Recipe, RecipeIngredient
from app.models.shopping_list_item import ShoppingListItem
from app.services import shopping_list_service
from app.services.sms import FakeSender


@pytest.fixture()
def api_client(app, db_session):
    """Provide a TestClient whose ``get_db`` dependency is ``db_session``."""

    def _override_get_db() -> Session:
        return db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


def _seed_item(db: Session, name: str, minutes_ago: int, **overrides) -> ShoppingListItem:
    """Insert a shopping-list item with an explicit ``created_at``.

    Args:
        db: The database session.
        name: Item name.
        minutes_ago: How old the row should appear.
        overrides: Optional ``quantity``, ``unit``, ``done`` fields.

    Returns:
        The persisted item.
    """
    item = ShoppingListItem(
        name=name,
        quantity=overrides.get("quantity"),
        unit=overrides.get("unit"),
        done=overrides.get("done", False),
        created_at=datetime.now(UTC) - timedelta(minutes=minutes_ago),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _seed_recipe(db: Session, servings: int | None, ingredients: list[tuple]) -> Recipe:
    """Insert a recipe with ingredient lines.

    Args:
        db: The database session.
        servings: Recipe servings, or ``None`` for unknown.
        ingredients: ``(name, quantity, unit)`` tuples.

    Returns:
        The persisted recipe.
    """
    recipe = Recipe(
        title="Stir-Fry",
        source_url=None,
        directions="Step one.\nStep two.",
        servings=servings,
    )
    recipe.ingredients = [
        RecipeIngredient(name=name, quantity=quantity, unit=unit)
        for name, quantity, unit in ingredients
    ]
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return recipe


def test_list_items_orders_by_created_at_asc(api_client, db_session):
    """Oldest item first."""
    old = _seed_item(db_session, "chicken breast", minutes_ago=60, quantity=1.25, unit="lb")
    new = _seed_item(db_session, "onions", minutes_ago=1, quantity=3.0, unit="each")
    response = api_client.get("/api/v1/shopping-list")
    assert response.status_code == 200
    listed = response.json()
    assert [item["id"] for item in listed] == [str(old.id), str(new.id)]


def test_add_item_returns_201(api_client):
    """POST creates an item and returns it."""
    response = api_client.post(
        "/api/v1/shopping-list/items",
        json={"name": "chicken breast", "quantity": 1.75, "unit": "lb"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "chicken breast"
    assert body["quantity"] == 1.75
    assert body["unit"] == "lb"
    assert body["done"] is False
    assert body["id"]


def test_add_item_without_quantity_or_unit(api_client):
    """Free-form lines store null quantity and unit."""
    response = api_client.post("/api/v1/shopping-list/items", json={"name": "salt"})
    assert response.status_code == 201
    body = response.json()
    assert body["quantity"] is None
    assert body["unit"] is None


def test_add_item_rejects_empty_name(api_client):
    """An empty name fails request validation with 422."""
    response = api_client.post("/api/v1/shopping-list/items", json={"name": ""})
    assert response.status_code == 422
    assert response.json()["code"] == "validation-error"


def test_update_item_returns_200(api_client, db_session):
    """PATCH applies only the given fields."""
    item = _seed_item(db_session, "chicken breast", minutes_ago=5, quantity=1.75, unit="lb")
    response = api_client.patch(
        f"/api/v1/shopping-list/items/{item.id}", json={"quantity": 2.5, "done": True}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["quantity"] == 2.5
    assert body["done"] is True
    assert body["name"] == "chicken breast"  # untouched
    assert body["unit"] == "lb"  # untouched


def test_update_unknown_item_returns_404(api_client):
    """Unknown item id on PATCH yields the standard not-found body."""
    response = api_client.patch(f"/api/v1/shopping-list/items/{uuid.uuid4()}", json={"done": True})
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "not-found"


def test_add_item_rounds_quantity_to_two_decimals(api_client, db_session):
    """POST rounds a user-supplied quantity to 2 decimals before storing."""
    response = api_client.post(
        "/api/v1/shopping-list/items",
        json={"name": "milk", "quantity": 1.234, "unit": "cup"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["quantity"] == 1.23
    stored = db_session.get(ShoppingListItem, uuid.UUID(body["id"]))
    assert stored is not None
    assert stored.quantity == pytest.approx(1.23)


def test_add_item_rounds_whole_quantity_to_float(api_client):
    """A whole number quantity stores as a float (2 -> 2.0)."""
    response = api_client.post(
        "/api/v1/shopping-list/items", json={"name": "onions", "quantity": 2, "unit": "each"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["quantity"] == 2.0


def test_add_item_rejects_negative_quantity(api_client):
    """A negative quantity fails validation with the standard error shape."""
    response = api_client.post(
        "/api/v1/shopping-list/items", json={"name": "milk", "quantity": -1.5, "unit": "cup"}
    )
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "validation-error"


def test_update_item_rounds_quantity_to_two_decimals(api_client, db_session):
    """PATCH rounds a user-supplied quantity to 2 decimals before storing."""
    item = _seed_item(db_session, "milk", minutes_ago=5, quantity=1.0, unit="cup")
    response = api_client.patch(f"/api/v1/shopping-list/items/{item.id}", json={"quantity": 1.234})
    assert response.status_code == 200, response.text
    assert response.json()["quantity"] == 1.23
    db_session.refresh(item)
    assert item.quantity == pytest.approx(1.23)


def test_update_item_rejects_negative_quantity(api_client, db_session):
    """A negative quantity on PATCH fails validation with the standard shape."""
    item = _seed_item(db_session, "milk", minutes_ago=5, quantity=1.0, unit="cup")
    response = api_client.patch(f"/api/v1/shopping-list/items/{item.id}", json={"quantity": -0.5})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "validation-error"


def test_delete_item_returns_204(api_client, db_session):
    """DELETE removes the item."""
    item = _seed_item(db_session, "onions", minutes_ago=5, quantity=3.0, unit="each")
    item_id = item.id
    response = api_client.delete(f"/api/v1/shopping-list/items/{item_id}")
    assert response.status_code == 204
    assert db_session.get(ShoppingListItem, item_id) is None


def test_delete_unknown_item_returns_404(api_client):
    """Unknown item id on DELETE yields not-found."""
    response = api_client.delete(f"/api/v1/shopping-list/items/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_bulk_delete_removes_listed_items(api_client, db_session):
    """DELETE /shopping-list/items removes exactly the listed ids."""
    first = _seed_item(db_session, "chicken breast", minutes_ago=10, quantity=1.75, unit="lb")
    second = _seed_item(db_session, "onions", minutes_ago=5, quantity=3.0, unit="each")
    kept = _seed_item(db_session, "salt", minutes_ago=1)
    response = api_client.request(
        "DELETE", "/api/v1/shopping-list/items", json={"ids": [str(first.id), str(second.id)]}
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 2}
    assert db_session.get(ShoppingListItem, first.id) is None
    assert db_session.get(ShoppingListItem, second.id) is None
    assert db_session.get(ShoppingListItem, kept.id) is not None


def test_bulk_delete_ignores_unknown_ids(api_client, db_session):
    """Unknown ids in the bulk list are skipped, not an error."""
    item = _seed_item(db_session, "onions", minutes_ago=5, quantity=3.0, unit="each")
    response = api_client.request(
        "DELETE", "/api/v1/shopping-list/items", json={"ids": [str(item.id), str(uuid.uuid4())]}
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 1}
    assert db_session.get(ShoppingListItem, item.id) is None


def test_bulk_delete_empty_ids_returns_422(api_client):
    """An empty ids list fails validation with the standard error shape."""
    response = api_client.request("DELETE", "/api/v1/shopping-list/items", json={"ids": []})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "validation-error"


def test_toggle_done_flips_the_flag(api_client, db_session):
    """POST .../done flips ``done`` and returns the item."""
    item = _seed_item(db_session, "chicken breast", minutes_ago=5, quantity=1.75, unit="lb")
    response = api_client.post(f"/api/v1/shopping-list/items/{item.id}/done")
    assert response.status_code == 200
    assert response.json()["done"] is True
    response = api_client.post(f"/api/v1/shopping-list/items/{item.id}/done")
    assert response.status_code == 200
    assert response.json()["done"] is False


def test_toggle_done_unknown_item_returns_404(api_client):
    """Unknown item id on the done toggle yields not-found."""
    response = api_client.post(f"/api/v1/shopping-list/items/{uuid.uuid4()}/done")
    assert response.status_code == 404
    assert response.json()["code"] == "not-found"


def test_add_recipe_ingredients_merges_scaled_quantities(api_client, db_session):
    """Worked example: 1.75 lb + 1.25 lb chicken breast at servings 4 -> 3 lb."""
    _seed_item(db_session, "chicken breast", minutes_ago=10, quantity=1.25, unit="lb")
    recipe = _seed_recipe(db_session, servings=4, ingredients=[("chicken breast", 1.75, "lb")])
    response = api_client.post(
        "/api/v1/shopping-list/add-recipe-ingredients",
        json={"recipe_id": str(recipe.id), "servings": 4},
    )
    assert response.status_code == 200, response.text
    listed = response.json()
    assert len(listed) == 1
    assert listed[0]["name"] == "chicken breast"
    assert listed[0]["quantity"] == pytest.approx(3.0)
    assert listed[0]["unit"] == "lb"


def test_add_recipe_ingredients_scales_by_servings(api_client, db_session):
    """Servings 2 on a 4-serving recipe halves the ingredient."""
    recipe = _seed_recipe(db_session, servings=4, ingredients=[("chicken breast", 1.75, "lb")])
    response = api_client.post(
        "/api/v1/shopping-list/add-recipe-ingredients",
        json={"recipe_id": str(recipe.id), "servings": 2},
    )
    assert response.status_code == 200
    listed = response.json()
    assert len(listed) == 1
    assert listed[0]["quantity"] == pytest.approx(0.875)


def test_add_recipe_ingredients_unknown_recipe_returns_404(api_client):
    """Unknown recipe id yields not-found."""
    response = api_client.post(
        "/api/v1/shopping-list/add-recipe-ingredients",
        json={"recipe_id": str(uuid.uuid4()), "servings": 2},
    )
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not-found"
    assert body["details"]["recipe_id"]


def test_add_recipe_ingredients_rejects_zero_servings(api_client, db_session):
    """Servings must be >= 1; zero fails validation with 422."""
    recipe = _seed_recipe(db_session, servings=4, ingredients=[("chicken breast", 1.75, "lb")])
    response = api_client.post(
        "/api/v1/shopping-list/add-recipe-ingredients",
        json={"recipe_id": str(recipe.id), "servings": 0},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation-error"


def test_sms_sends_only_unchecked_items(api_client, db_session, monkeypatch):
    """The SMS body contains one line per unchecked item, in list order."""
    _seed_item(db_session, "chicken breast", minutes_ago=10, quantity=3.0, unit="lb")
    checked = _seed_item(db_session, "onions", minutes_ago=5, quantity=3.0, unit="each")
    _seed_item(db_session, "salt", minutes_ago=1)
    db_session.get(ShoppingListItem, checked.id).done = True
    db_session.commit()

    sender = FakeSender()
    monkeypatch.setattr(shopping_list_service, "get_sms_sender", lambda: sender)

    response = api_client.post("/api/v1/shopping-list/sms", json={"phone": "+12015550123"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sent"] is True
    assert body["recipient"] == "+12015550123"
    assert body["error"] is None
    assert body["body"] == "3 lb chicken breast\nsalt"
    assert len(sender.sent) == 1
    assert sender.sent[0] == ("+12015550123", "3 lb chicken breast\nsalt")


def test_sms_invalid_phone_returns_422(api_client):
    """A non-E.164 phone number fails validation with 422."""
    response = api_client.post("/api/v1/shopping-list/sms", json={"phone": "not-a-phone"})
    assert response.status_code == 422
    assert response.json()["code"] == "validation-error"
