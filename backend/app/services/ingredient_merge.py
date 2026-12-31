"""Ingredient merge engine for the shared shopping list.

Exact transcription of the task 13 Decision pseudocode: unit aliasing,
name normalization (lowercase, strip punctuation, alias table, simple
plural strip), unit classes, canonical conversion, and the merge itself.
Scaling happens on the recipe side (:func:`scale_ingredient`); the list
side only merges. Display formatting lives here too
(:func:`format_quantity`, :func:`format_list_item`).
"""

import re
from typing import Any

UNIT_ALIAS: dict[str, str] = {  # input token -> canonical family token
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "tsp": "tsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "tbs": "tbs",
    "tbsp": "tbs",
    "tablespoon": "tbs",
    "tablespoons": "tbs",
    "cup": "cup",
    "cups": "cup",
    "floz": "floz",
    "fl oz": "floz",
    "fluid ounce": "floz",
    "fluid ounces": "floz",
    "each": "each",
    "ea": "each",
    "piece": "each",
    "pieces": "each",
}

TO_CANONICAL: dict[str, tuple[str, float]] = {  # canonical token -> (display unit, factor)
    "lb": ("lb", 1.0),
    "oz": ("lb", 1 / 16),
    "g": ("lb", 0.0220462262),
    "kg": ("lb", 2.20462262),
    "cup": ("cup", 1.0),
    "tsp": ("cup", 1 / 48),
    "tbs": ("cup", 1 / 16),
    "floz": ("cup", 1 / 8),
    "each": ("each", 1.0),
}

NAME_ALIAS: dict[str, str] = {  # keys are post-punctuation-replacement (space-separated)
    "all purpose flour": "flour",
    "ap flour": "flour",
    "white flour": "flour",
}

_NON_ALNUM_RUN = re.compile(r"[^a-z0-9]+")


def _strip_plural(s: str) -> str:
    """Apply the Q2 plural-stripping rules to a normalized name.

    Args:
        s: Already lowercased, punctuation-stripped, alias-applied name.

    Returns:
        The name with a simple trailing plural removed, first match wins.
    """
    if len(s) > 4 and s.endswith("es") and not s.endswith("ness"):
        return s[:-2]
    if len(s) > 4 and s.endswith("s") and not s.endswith("ss") and not s.endswith("us"):
        return s[:-1]
    return s


def normalize_name(raw: str) -> str:
    """Normalize an ingredient name for matching.

    Lowercase, trim, replace runs of non-alphanumeric characters with a
    single space, collapse whitespace, apply the alias table, then strip a
    simple trailing plural.

    Args:
        raw: Raw ingredient name as stored or entered.

    Returns:
        The normalized name used as the match key.
    """
    s = raw.lower().strip()
    s = _NON_ALNUM_RUN.sub(" ", s)
    s = " ".join(s.split())
    s = NAME_ALIAS.get(s, s)
    return _strip_plural(s)


def normalize_unit(raw: str | None) -> str | None:
    """Normalize a unit string for matching.

    ``None`` stays ``None``. Otherwise lowercase, trim, strip a trailing
    period, and map through the alias table; unknown units pass through as
    free-text.

    Args:
        raw: Raw unit string, or ``None`` for free-form items.

    Returns:
        The normalized unit token, or ``None``.
    """
    if raw is None:
        return None
    u = raw.lower().strip().rstrip(".")
    return UNIT_ALIAS.get(u, u)


def unit_class(u: str | None) -> str | None:
    """Return the canonical unit class of a normalized unit.

    ``None`` is its own class (free-form). Known units map to their
    canonical token; unknown free-text units are their own class.

    Args:
        u: A normalized unit (see :func:`normalize_unit`), or ``None``.

    Returns:
        The canonical unit token, the free-text token, or ``None``.
    """
    if u is None:
        return None
    return TO_CANONICAL.get(u, (u, 1.0))[0]


def to_canonical(qty: float, u: str | None) -> float:
    """Convert a quantity into its unit family's canonical unit.

    Args:
        qty: The numeric quantity (not ``None``).
        u: A normalized unit (see :func:`normalize_unit`), or ``None``.

    Returns:
        ``qty`` multiplied by the family factor (1.0 for free-form).
    """
    return qty * TO_CANONICAL.get(u or "", (u, 1.0))[1]


def merge_ingredient(
    items: list[dict[str, Any]], name: str, qty: float | None, unit: str | None
) -> None:
    """Merge one ingredient into the list of item dicts, in place.

    Match key is ``(normalize_name(name), unit_class(normalize_unit(unit)))``.
    Same class: sum in the canonical unit. Free-form vs numeric: separate
    row. Both free-form: keep the existing row. No match: append a new row
    stored in the canonical unit.

    Args:
        items: The mutable list of item dicts (``name``, ``quantity``,
            ``unit``, ``done``) being merged into.
        name: Ingredient name to merge.
        qty: Numeric quantity, or ``None`` for free-form items.
        unit: Unit string, or ``None`` for free-form items.
    """
    n, u = normalize_name(name), normalize_unit(unit)
    row = next(
        (
            r
            for r in items
            if normalize_name(r["name"]) == n
            and unit_class(normalize_unit(r["unit"])) == unit_class(u)
        ),
        None,
    )
    if row is None:
        canon = unit_class(u)
        items.append(
            {
                "name": name,
                "quantity": to_canonical(qty, u) if qty is not None else None,
                "unit": canon,
                "done": False,
            }
        )
        return
    if qty is None and row["quantity"] is None:
        return  # both free-form: keep one row
    if qty is None or row["quantity"] is None:
        items.append({"name": name, "quantity": qty, "unit": unit_class(u), "done": False})
        return  # free-form vs numeric: separate row
    # Same unit class: convert the existing row to canonical, then sum.
    row["quantity"] = to_canonical(row["quantity"], row["unit"]) + to_canonical(qty, u)
    row["unit"] = unit_class(u)


def scale_ingredient(qty: float | None, factor: float) -> float | None:
    """Scale a recipe ingredient quantity for the requested servings.

    ``None`` stays ``None``; otherwise the quantity is multiplied by the
    factor with plain float math and no rounding.

    Args:
        qty: The ingredient quantity, or ``None``.
        factor: ``servings / recipe.servings`` (1.0 when unknown).

    Returns:
        The scaled quantity, or ``None``.
    """
    if qty is None:
        return None
    return qty * factor


def format_quantity(q: float) -> str:
    """Format a quantity for display: round to 2 decimals, trim zeros.

    Args:
        q: The quantity to format.

    Returns:
        A string such as ``3``, ``1.75``, or ``0.46``.
    """
    rounded = round(q, 2)
    text = f"{rounded:.2f}".rstrip("0").rstrip(".")
    return text


def format_list_item(name: str, qty: float | None, unit: str | None) -> str:
    """Format one shopping-list item for display (SMS body lines).

    ``quantity`` ``None`` renders the lowercased name alone; unit ``each``
    drops the unit (``3 onions``); anything else renders ``{qty} {unit}
    {name}`` with the name lowercased.

    Args:
        name: Display name of the item.
        qty: Quantity in the item's canonical unit, or ``None``.
        unit: Canonical or free-text unit, or ``None``.

    Returns:
        The display line for the item.
    """
    display = name.lower()
    if qty is None:
        return display
    q = format_quantity(qty)
    if unit == "each":
        return f"{q} {display}"
    return f"{q} {unit} {display}"
