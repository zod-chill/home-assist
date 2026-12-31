"""Recipe business logic: URL extraction, LLM parsing, and CRUD.

Owns the whole recipe pipeline: fetch the page text with httpx, ask the
OpenAI-compatible LLM endpoint for strict JSON matching the task 13 Q7
contract, validate with :class:`LlmRecipe`, and persist the recipe plus
its ingredients in one transaction. Nothing is persisted on any failure.
The source page's ``og:image`` is fetched best-effort on the same pass;
image failures never fail ingestion. Routes stay thin and delegate here.
"""

import json
import logging
import re
from typing import Any, NamedTuple
from urllib.parse import urljoin

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.recipe import Recipe, RecipeIngredient
from app.schemas.recipes import RecipeRead

logger = logging.getLogger(__name__)

LLM_TIMEOUT_SECONDS = 15.0
FETCH_TIMEOUT_SECONDS = 15.0
IMAGE_TIMEOUT_SECONDS = 15.0
IMAGE_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB cap on stored image bytes

_SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>", re.DOTALL | re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_META_TAG_RE = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_OG_IMAGE_ATTR_RE = re.compile(r"""property=["']og:image["']""", re.IGNORECASE)
_META_CONTENT_RE = re.compile(r"""content=["']([^"']*)["']""", re.IGNORECASE)

_SYSTEM_PROMPT = (
    "You extract recipe data from a web page. Respond with STRICT JSON only — no prose, "
    "no markdown, no code fences. The JSON must match exactly this shape:\n"
    '{"title": "string", "servings": number|null, "directions": ["string"], '
    '"ingredients": [{"name": "string", "quantity": number|null, "unit": string|null}]}\n'
    "Constraints for ingredients[]:\n"
    "- name: non-empty plain noun phrase, lowercase, no quantity/unit words "
    '("chicken breast", not "1 lb chicken breast").\n'
    '- quantity: positive number when parseable; null for "to taste".\n'
    "- unit: null for free-form; otherwise a single lowercase token, preferring the "
    "vocabulary oz, lb, tsp, tbs, cup, each; anything else a single-word free-text unit "
    '(can, bunch, cloves, pinch, sprig). "a pinch" -> quantity=1, unit="pinch"; '
    '"to taste" -> null, null.\n'
    "directions is an array of one string per step."
)


class LlmIngredient(BaseModel):
    """One ingredient line as returned by the LLM (Q7 contract)."""

    name: str
    quantity: float | None
    unit: str | None


class LlmRecipe(BaseModel):
    """The full strict-JSON recipe shape the LLM must return (Q7 contract)."""

    title: str
    servings: float | None
    directions: list[str]
    ingredients: list[LlmIngredient]


class RecipeServiceError(Exception):
    """Base class for recipe service errors.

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


class RecipeNotFoundError(RecipeServiceError):
    """Raised when a recipe id does not exist (404)."""

    def __init__(self, recipe_id: str):
        super().__init__(
            404, "not-found", f"recipe not found: {recipe_id}", {"recipe_id": recipe_id}
        )


class RecipeImageNotFoundError(RecipeServiceError):
    """Raised when a recipe exists but has no stored image (404)."""

    def __init__(self, recipe_id: str):
        super().__init__(
            404,
            "image-not-found",
            f"recipe has no stored image: {recipe_id}",
            {"recipe_id": recipe_id},
        )


class RecipeUpstreamError(RecipeServiceError):
    """Raised when page fetch or LLM extraction fails (502).

    Attributes:
        stage: Which pipeline stage failed, ``"fetch"`` or ``"llm"``.
        url: The source URL that failed.
    """

    def __init__(self, stage: str, url: str, message: str):
        super().__init__(502, "upstream-error", message, {"stage": stage, "url": url})


def _strip_code_fences(text: str) -> str:
    """Strip surrounding markdown code fences from an LLM response.

    Args:
        text: Raw LLM message content.

    Returns:
        The content with any leading/trailing code fences removed.
    """
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```[a-zA-Z]*\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    return stripped.strip()


class PageContent(NamedTuple):
    """A fetched page: readable text plus the raw HTML.

    Attributes:
        text: The page reduced to readable text (tags stripped,
            whitespace collapsed).
        html: The raw response body, kept for image-link extraction.
    """

    text: str
    html: str


def fetch_page(url: str, settings: Settings) -> PageContent:
    """Fetch a page and reduce it to readable text, keeping the raw HTML.

    GETs the URL with redirects followed and a 15-second timeout. The raw
    body is returned as-is; ``text`` strips script/style/noscript blocks
    and all remaining tags and collapses whitespace.

    Args:
        url: The recipe page URL.
        settings: Application settings (unused beyond symmetry).

    Returns:
        The page text and the raw HTML.

    Raises:
        RecipeUpstreamError: With stage ``"fetch"`` on any transport error.
    """
    try:
        with httpx.Client(follow_redirects=True, timeout=FETCH_TIMEOUT_SECONDS) as client:
            response = client.get(url)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RecipeUpstreamError("fetch", url, f"page fetch failed: {exc}") from exc
    html = response.text
    text = _SCRIPT_STYLE_RE.sub(" ", html)
    text = _TAG_RE.sub(" ", text)
    return PageContent(text=_WS_RE.sub(" ", text).strip(), html=html)


def fetch_page_text(url: str, settings: Settings) -> str:
    """Fetch a page and reduce it to readable text.

    Thin wrapper over :func:`fetch_page` returning only the text.

    Args:
        url: The recipe page URL.
        settings: Application settings.

    Returns:
        The page text with collapsed whitespace.

    Raises:
        RecipeUpstreamError: With stage ``"fetch"`` on any transport error.
    """
    return fetch_page(url, settings).text


def _extract_og_image_url(html: str) -> str | None:
    """Find the ``og:image`` content attribute in raw HTML.

    Args:
        html: The raw page HTML.

    Returns:
        The image URL as written, or ``None`` when the page declares no
        ``og:image``. Attribute order within the tag does not matter.
    """
    for match in _META_TAG_RE.finditer(html):
        tag = match.group(0)
        if _OG_IMAGE_ATTR_RE.search(tag):
            content = _META_CONTENT_RE.search(tag)
            if content and content.group(1).strip():
                return content.group(1).strip()
    return None


def fetch_recipe_image(
    html: str, page_url: str, settings: Settings
) -> tuple[bytes | None, str | None]:
    """Best-effort fetch of the page's ``og:image`` bytes.

    Extracts the ``og:image`` URL from the raw HTML, resolves it against
    the page URL, and GETs it with redirects followed and a 15-second
    timeout. Never raises: a missing URL, transport error, non-200
    status, or image over :data:`IMAGE_MAX_BYTES` all yield
    ``(None, None)`` so ingestion can continue without an image.

    Args:
        html: The raw page HTML.
        page_url: The page URL the image URL resolves against.
        settings: Application settings (unused beyond symmetry).

    Returns:
        The image bytes and the captured Content-Type (possibly ``None``),
        or ``(None, None)`` when no image could be stored.
    """
    image_url = _extract_og_image_url(html)
    if image_url is None:
        return None, None
    image_url = urljoin(page_url, image_url)
    try:
        with httpx.Client(follow_redirects=True, timeout=IMAGE_TIMEOUT_SECONDS) as client:
            response = client.get(image_url)
            if response.status_code != 200:
                logger.warning(
                    "recipe image fetch got status %s for %s",
                    response.status_code,
                    image_url,
                )
                return None, None
            content = response.content
            content_type = response.headers.get("content-type")
    except httpx.HTTPError as exc:
        logger.warning("recipe image fetch failed for %s: %s", image_url, exc)
        return None, None
    if len(content) > IMAGE_MAX_BYTES:
        logger.warning(
            "recipe image at %s is %d bytes, over the %d-byte cap",
            image_url,
            len(content),
            IMAGE_MAX_BYTES,
        )
        return None, None
    return content, content_type


def call_llm(page_text: str, settings: Settings) -> dict:
    """Ask the LLM endpoint for the recipe as strict JSON.

    POSTs to ``{llm_url}/chat/completions`` with the Q7 system prompt and
    the page text as the user message, parses ``choices[0].message.content``
    as JSON (tolerating surrounding code fences), and validates it with
    :class:`LlmRecipe`.

    Args:
        page_text: The reduced page text to extract from.
        settings: Application settings providing ``llm_url`` and ``llm_model``.

    Returns:
        The validated recipe as a dict.

    Raises:
        RecipeUpstreamError: With stage ``"llm"`` on transport error,
            malformed JSON, or schema validation failure.
    """
    payload = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": page_text},
        ],
    }
    url = f"{settings.llm_url.rstrip('/')}/chat/completions"
    try:
        with httpx.Client(timeout=LLM_TIMEOUT_SECONDS) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise RecipeUpstreamError("llm", settings.llm_url, f"LLM request failed: {exc}") from exc
    try:
        data = json.loads(_strip_code_fences(str(content)))
        return LlmRecipe.model_validate(data).model_dump()
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise RecipeUpstreamError(
            "llm", settings.llm_url, f"LLM returned malformed recipe JSON: {exc}"
        ) from exc


def create_recipe_from_url(db: Session, url: str) -> RecipeRead:
    """Extract a recipe from a URL and persist it.

    Fetches the page, calls the LLM with one retry on malformed JSON or
    transport error, best-effort fetches the page's ``og:image``, and
    persists the recipe plus its ingredients in one transaction. Nothing
    is persisted on any failure; image failures never fail ingestion.

    Args:
        db: The database session.
        url: The recipe page URL.

    Returns:
        The persisted recipe as :class:`RecipeRead`.

    Raises:
        RecipeUpstreamError: With stage ``"fetch"`` or ``"llm"`` (502).
    """
    settings = get_settings()
    page = fetch_page(url, settings)
    try:
        llm_recipe = call_llm(page.text, settings)
    except RecipeUpstreamError:
        llm_recipe = call_llm(page.text, settings)  # one retry
    image, image_content_type = fetch_recipe_image(page.html, url, settings)
    recipe = Recipe(
        title=llm_recipe["title"],
        source_url=url,
        directions="\n".join(llm_recipe["directions"]),
        servings=round(llm_recipe["servings"]) if llm_recipe["servings"] is not None else None,
        image=image,
        image_content_type=image_content_type,
    )
    recipe.ingredients = [
        RecipeIngredient(name=ing["name"], quantity=ing["quantity"], unit=ing["unit"])
        for ing in llm_recipe["ingredients"]
    ]
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return _to_read(recipe)


def list_recipes(db: Session) -> list[RecipeRead]:
    """List all recipes, newest first.

    Args:
        db: The database session.

    Returns:
        All recipes ordered by ``created_at`` descending.
    """
    recipes = db.scalars(select(Recipe).order_by(Recipe.created_at.desc())).all()
    return [_to_read(r) for r in recipes]


def get_recipe(db: Session, recipe_id: str) -> RecipeRead:
    """Fetch one recipe by id.

    Args:
        db: The database session.
        recipe_id: The recipe UUID as a string.

    Returns:
        The recipe as :class:`RecipeRead`.

    Raises:
        RecipeNotFoundError: If no recipe has that id (404).
    """
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise RecipeNotFoundError(recipe_id)
    return _to_read(recipe)


def update_recipe(db: Session, recipe_id: str, changes: dict[str, Any]) -> RecipeRead:
    """Partially update a recipe; ``ingredients`` replaces the whole set.

    Args:
        db: The database session.
        recipe_id: The recipe UUID as a string.
        changes: Fields to apply; ``ingredients`` (when present) replaces
            the entire ingredient set.

    Returns:
        The updated recipe as :class:`RecipeRead`.

    Raises:
        RecipeNotFoundError: If no recipe has that id (404).
    """
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise RecipeNotFoundError(recipe_id)
    for field in ("title", "servings", "directions"):
        if field in changes and changes[field] is not None:
            setattr(recipe, field, changes[field])
    if "ingredients" in changes and changes["ingredients"] is not None:
        recipe.ingredients = [
            RecipeIngredient(name=ing["name"], quantity=ing.get("quantity"), unit=ing.get("unit"))
            for ing in changes["ingredients"]
        ]
    db.commit()
    db.refresh(recipe)
    return _to_read(recipe)


def delete_recipe(db: Session, recipe_id: str) -> None:
    """Delete a recipe; its ingredients cascade.

    Args:
        db: The database session.
        recipe_id: The recipe UUID as a string.

    Raises:
        RecipeNotFoundError: If no recipe has that id (404).
    """
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise RecipeNotFoundError(recipe_id)
    db.delete(recipe)
    db.commit()


def get_recipe_image(db: Session, recipe_id: str) -> tuple[bytes, str | None]:
    """Return a recipe's stored image bytes and content type.

    Args:
        db: The database session.
        recipe_id: The recipe id.

    Returns:
        The image bytes and the stored content type (possibly ``None``).

    Raises:
        RecipeNotFoundError: When the recipe does not exist.
        RecipeImageNotFoundError: When the recipe has no stored image.
    """
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise RecipeNotFoundError(recipe_id)
    if recipe.image is None:
        raise RecipeImageNotFoundError(recipe_id)
    return recipe.image, recipe.image_content_type


def _to_read(recipe: Recipe) -> RecipeRead:
    """Convert a Recipe ORM object to its read schema.

    Args:
        recipe: The recipe to convert.

    Returns:
        The recipe as :class:`RecipeRead`, including the ``has_image``
        flag computed from the stored image bytes.
    """
    read = RecipeRead.model_validate(recipe)
    return read.model_copy(update={"has_image": recipe.image is not None})
