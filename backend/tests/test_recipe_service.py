"""Service tests for the recipe pipeline (mocked httpx, real database).

Covers the happy path, the one-retry-on-malformed-JSON rule, code-fence
tolerance, fetch failures, the nothing-persisted-on-failure contract, and
the best-effort image capture (persisted on success, NULL on every
failure mode).
"""

import json
from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.recipe import Recipe, RecipeIngredient
from app.services.recipe_service import (
    IMAGE_MAX_BYTES,
    RecipeUpstreamError,
    create_recipe_from_url,
)

URL = "https://example.com/recipes/chicken-stir-fry"

_PAGE_HTML = (
    "<html><head><style>.x{color:red}</style></head><body>"
    "<h1>Weeknight Chicken Stir-Fry</h1><script>track()</script>"
    "<p>Serves 4. Heat oil in a large skillet.</p></body></html>"
)

_PAGE_HTML_WITH_IMAGE = (
    "<html><head>"
    '<meta property="og:image" content="/images/stir-fry.jpg">'
    "</head><body>"
    "<h1>Weeknight Chicken Stir-Fry</h1><script>track()</script>"
    "<p>Serves 4. Heat oil in a large skillet.</p></body></html>"
)

_IMAGE_BYTES = b"\xff\xd8\xff\xe0fake-jpeg-bytes"

_LLM_RECIPE = {
    "title": "Weeknight Chicken Stir-Fry",
    "servings": 3.6,
    "directions": ["Heat oil in a large skillet.", "Brown the chicken."],
    "ingredients": [
        {"name": "chicken breast", "quantity": 1.75, "unit": "lb"},
        {"name": "salt", "quantity": None, "unit": None},
    ],
}


@pytest.fixture
def clear_settings_cache() -> Iterator[None]:
    """Clear ``get_settings``'s cache so environment changes are picked up."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def llm_env(monkeypatch: pytest.MonkeyPatch, clear_settings_cache: None) -> None:
    """Point the LLM settings at a deterministic test URL and model."""
    monkeypatch.setenv("LLM_URL", "http://llm.test:8080/v1")
    monkeypatch.setenv("LLM_MODEL", "claude-local")


def _llm_response(content: str) -> MagicMock:
    """Build a mocked chat-completions response carrying ``content``."""
    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"choices": [{"message": {"content": content}}]}
    return response


def _image_response(content: bytes, content_type: str = "image/jpeg") -> MagicMock:
    """Build a mocked image response carrying bytes and a Content-Type."""
    response = MagicMock()
    response.status_code = 200
    response.content = content
    response.headers = {"content-type": content_type}
    return response


def _mock_httpx(
    page_html: str, llm_contents: list[str], image: MagicMock | None = None
) -> MagicMock:
    """Build a mocked ``httpx.Client`` serving the page and LLM contents.

    Args:
        page_html: The HTML body returned by the first ``GET`` (the page).
        llm_contents: Successive ``POST`` message contents; each entry is
            returned by the next call.
        image: Optional mocked image response returned by the second
            ``GET`` (the ``og:image`` fetch).

    Returns:
        A MagicMock ready to patch ``httpx.Client`` with.
    """
    client = MagicMock()
    client.__enter__.return_value = client  # the service uses ``with httpx.Client(...)``
    page = MagicMock()
    page.text = page_html
    page.raise_for_status.return_value = None
    gets: list[MagicMock] = [page]
    if image is not None:
        gets.append(image)
    client.get.side_effect = gets
    client.post.side_effect = [_llm_response(content) for content in llm_contents]
    return client


def test_create_recipe_from_url_persists_recipe_and_ingredients(db_session: Session, llm_env):
    """Happy path: page fetched, LLM parsed, recipe and ingredients stored."""
    client = _mock_httpx(_PAGE_HTML, [json.dumps(_LLM_RECIPE)])
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.title == "Weeknight Chicken Stir-Fry"
    assert recipe.source_url == URL
    assert recipe.servings == 4  # 3.6 rounded
    assert recipe.directions == "Heat oil in a large skillet.\nBrown the chicken."
    assert [(i.name, i.quantity, i.unit) for i in recipe.ingredients] == [
        ("chicken breast", 1.75, "lb"),
        ("salt", None, None),
    ]
    assert db_session.scalar(select(func.count()).select_from(Recipe)) == 1
    assert db_session.scalar(select(func.count()).select_from(RecipeIngredient)) == 2


def test_malformed_json_retries_once_then_raises_and_persists_nothing(db_session: Session, llm_env):
    """Two malformed LLM responses raise stage-llm 502; nothing is stored."""
    client = _mock_httpx(_PAGE_HTML, ["not json", "still not json"])
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        with pytest.raises(RecipeUpstreamError) as exc_info:
            create_recipe_from_url(db_session, URL)
    assert exc_info.value.details["stage"] == "llm"
    assert exc_info.value.status_code == 502
    assert client.post.call_count == 2  # original + exactly one retry
    assert db_session.scalar(select(func.count()).select_from(Recipe)) == 0


def test_malformed_first_response_retries_and_succeeds(db_session: Session, llm_env):
    """A malformed first response is retried; the second response wins."""
    client = _mock_httpx(_PAGE_HTML, ["{broken", json.dumps(_LLM_RECIPE)])
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)
    assert recipe.title == "Weeknight Chicken Stir-Fry"
    assert client.post.call_count == 2


def test_code_fences_are_tolerated(db_session: Session, llm_env):
    """LLM output wrapped in markdown code fences still parses."""
    fenced = f"```json\n{json.dumps(_LLM_RECIPE)}\n```"
    client = _mock_httpx(_PAGE_HTML, [fenced])
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)
    assert recipe.title == "Weeknight Chicken Stir-Fry"


def test_fetch_failure_raises_stage_fetch_and_persists_nothing(db_session: Session, llm_env):
    """A transport error on the page GET raises stage-fetch 502."""
    client = MagicMock()
    client.__enter__.return_value = client
    client.get.side_effect = httpx.ConnectError("connection refused")
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        with pytest.raises(RecipeUpstreamError) as exc_info:
            create_recipe_from_url(db_session, URL)
    assert exc_info.value.details["stage"] == "fetch"
    assert exc_info.value.status_code == 502
    assert db_session.scalar(select(func.count()).select_from(Recipe)) == 0


def test_llm_transport_error_retries_then_raises(db_session: Session, llm_env):
    """Transport errors on the LLM call also get exactly one retry."""
    client = MagicMock()
    client.__enter__.return_value = client
    page = MagicMock()
    page.text = _PAGE_HTML
    page.raise_for_status.return_value = None
    client.get.return_value = page
    client.post.side_effect = [httpx.ConnectError("down"), httpx.ConnectError("down again")]
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        with pytest.raises(RecipeUpstreamError) as exc_info:
            create_recipe_from_url(db_session, URL)
    assert exc_info.value.details["stage"] == "llm"
    assert client.post.call_count == 2
    assert db_session.scalar(select(func.count()).select_from(Recipe)) == 0


def test_image_bytes_and_content_type_persisted_during_ingestion(db_session: Session, llm_env):
    """The og:image bytes and Content-Type are stored with the recipe."""
    client = _mock_httpx(
        _PAGE_HTML_WITH_IMAGE, [json.dumps(_LLM_RECIPE)], image=_image_response(_IMAGE_BYTES)
    )
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.has_image is True
    stored = db_session.scalar(select(Recipe))
    assert stored.image == _IMAGE_BYTES
    assert stored.image_content_type == "image/jpeg"
    # The image URL was resolved against the page URL.
    image_get = client.get.call_args_list[1]
    assert image_get.args == ("https://example.com/images/stir-fry.jpg",)


def test_missing_og_image_is_non_fatal(db_session: Session, llm_env):
    """A page without og:image still saves, with no image stored."""
    client = _mock_httpx(_PAGE_HTML, [json.dumps(_LLM_RECIPE)])
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.has_image is False
    stored = db_session.scalar(select(Recipe))
    assert stored.image is None
    assert stored.image_content_type is None
    assert client.get.call_count == 1  # only the page was fetched


def test_image_fetch_error_is_non_fatal(db_session: Session, llm_env):
    """A transport error on the image GET still saves the recipe."""
    client = _mock_httpx(_PAGE_HTML_WITH_IMAGE, [json.dumps(_LLM_RECIPE)], image=None)
    page = MagicMock()
    page.text = _PAGE_HTML_WITH_IMAGE
    page.raise_for_status.return_value = None
    client.get.side_effect = [page, httpx.ConnectError("image down")]
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.has_image is False
    stored = db_session.scalar(select(Recipe))
    assert stored.image is None


def test_image_over_cap_is_not_stored(db_session: Session, llm_env):
    """An image over the 5 MiB cap is not stored; the recipe still saves."""
    oversized = b"x" * (IMAGE_MAX_BYTES + 1)
    client = _mock_httpx(
        _PAGE_HTML_WITH_IMAGE, [json.dumps(_LLM_RECIPE)], image=_image_response(oversized)
    )
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.has_image is False
    stored = db_session.scalar(select(Recipe))
    assert stored.image is None


def test_image_non_200_status_is_not_stored(db_session: Session, llm_env):
    """A non-200 image response is not stored; the recipe still saves."""
    not_found = MagicMock()
    not_found.status_code = 404
    client = _mock_httpx(_PAGE_HTML_WITH_IMAGE, [json.dumps(_LLM_RECIPE)], image=not_found)
    with patch("app.services.recipe_service.httpx.Client", return_value=client):
        recipe = create_recipe_from_url(db_session, URL)

    assert recipe.has_image is False
    stored = db_session.scalar(select(Recipe))
    assert stored.image is None
