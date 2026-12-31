"""Unit tests for the ingredient merge engine (task 13 Decision).

Covers all eight worked examples plus the normalize/format rules.
"""

from app.services.ingredient_merge import (
    format_list_item,
    format_quantity,
    merge_ingredient,
    normalize_name,
    normalize_unit,
    scale_ingredient,
    to_canonical,
    unit_class,
)


def _item(name: str, quantity: float | None, unit: str | None) -> dict:
    """Build a merge-engine item dict.

    Args:
        name: Display name.
        quantity: Quantity or ``None``.
        unit: Unit or ``None``.

    Returns:
        An item dict ready for :func:`merge_ingredient`.
    """
    return {"name": name, "quantity": quantity, "unit": unit, "done": False}


def test_worked_example_1_chicken_breast_pounds():
    """1.75 lb + 1.25 lb chicken breast sums to 3 lb."""
    items = [_item("chicken breast", 1.75, "lb")]
    merge_ingredient(items, "chicken breast", 1.25, "lb")
    assert len(items) == 1
    assert items[0]["quantity"] == 3.0
    assert items[0]["unit"] == "lb"
    assert format_list_item(items[0]["name"], items[0]["quantity"], items[0]["unit"]) == (
        "3 lb chicken breast"
    )


def test_worked_example_2_cross_unit_ounces():
    """8 oz + 12 oz chicken sums to 1.25 lb; 4 oz + 12 oz sums to 1 lb."""
    items = [_item("chicken", 0.5, "lb")]  # 8 oz stored as 0.5 lb
    merge_ingredient(items, "chicken", 12, "oz")
    assert len(items) == 1
    assert items[0]["quantity"] == 1.25
    assert format_list_item(items[0]["name"], items[0]["quantity"], items[0]["unit"]) == (
        "1.25 lb chicken"
    )

    items2 = [_item("chicken", 0.25, "lb")]  # 4 oz stored as 0.25 lb
    merge_ingredient(items2, "chicken", 12, "oz")
    assert len(items2) == 1
    assert items2[0]["quantity"] == 1.0
    assert items2[0]["unit"] == "lb"


def test_worked_example_3_volume_family():
    """2 tbs sugar + 0.3333 cup sugar stores 0.4583 cup, displays 0.46 cup."""
    items = [_item("sugar", 0.125, "cup")]  # 2 tbs stored as 0.125 cup
    merge_ingredient(items, "sugar", 0.3333, "cup")
    assert len(items) == 1
    assert abs(items[0]["quantity"] - 0.4583) < 1e-9
    assert items[0]["unit"] == "cup"
    assert format_list_item(items[0]["name"], items[0]["quantity"], items[0]["unit"]) == (
        "0.46 cup sugar"
    )


def test_worked_example_4_incompatible_units():
    """1 can vs 2 cup coconut milk stay as separate rows."""
    items = [_item("coconut milk", 1, "can")]
    merge_ingredient(items, "coconut milk", 2, "cup")
    assert len(items) == 2
    assert (items[0]["quantity"], items[0]["unit"]) == (1, "can")
    assert (items[1]["quantity"], items[1]["unit"]) == (2, "cup")


def test_worked_example_5_free_form_both_null():
    """salt (null, null) + salt (null, null) keeps one row."""
    items = [_item("salt", None, None)]
    merge_ingredient(items, "salt", None, None)
    assert len(items) == 1
    assert items[0]["quantity"] is None
    assert items[0]["unit"] is None


def test_worked_example_6_free_form_vs_numeric():
    """salt (null, null) vs salt 2 tsp are separate rows."""
    items = [_item("salt", None, None)]
    merge_ingredient(items, "salt", 2, "tsp")
    assert len(items) == 2
    assert items[0]["quantity"] is None
    assert items[1]["quantity"] == 2 / 48
    assert items[1]["unit"] == "cup"
    assert format_list_item(items[1]["name"], items[1]["quantity"], items[1]["unit"]) == (
        "0.04 cup salt"
    )


def test_worked_example_7_scaling():
    """Scaling factor 0.5 turns 2 lb into 1 lb."""
    scaled = scale_ingredient(2.0, 0.5)
    assert scaled == 1.0
    items = []
    merge_ingredient(items, "chicken breast", scaled, "lb")
    assert items[0]["quantity"] == 1.0
    assert format_list_item(items[0]["name"], items[0]["quantity"], items[0]["unit"]) == (
        "1 lb chicken breast"
    )


def test_worked_example_8_plural_alias():
    """Onions 1 each + onion 2 each is one row stored 3 each, displayed '3 onions'."""
    items = [_item("Onions", 1, "each")]
    merge_ingredient(items, "onion", 2, "each")
    assert len(items) == 1
    assert items[0]["name"] == "Onions"  # display name keeps first row's casing
    assert items[0]["quantity"] == 3.0
    assert items[0]["unit"] == "each"
    assert format_list_item(items[0]["name"], items[0]["quantity"], items[0]["unit"]) == "3 onions"


def test_normalize_name_aliases_and_plurals():
    """Alias table and plural-strip rules behave per the Decision."""
    assert normalize_name("All-Purpose Flour") == "flour"
    assert normalize_name("ap flour") == "flour"
    assert normalize_name("white flour") == "flour"
    assert normalize_name("onions") == "onion"
    assert normalize_name("tomatoes") == "tomato"
    assert normalize_name("pears") == "pear"
    assert normalize_name("eggs") == "eggs"
    assert normalize_name("asparagus") == "asparagus"
    assert normalize_name("chicken breast") == "chicken breast"
    assert normalize_name("  Chicken   Breast!! ") == "chicken breast"


def test_normalize_unit_and_class():
    """Unit normalization, aliasing, and class mapping behave per the Decision."""
    assert normalize_unit(None) is None
    assert normalize_unit("LBS.") == "lb"
    assert normalize_unit("Tablespoons") == "tbs"
    assert normalize_unit("can") == "can"
    assert unit_class(None) is None
    assert unit_class("oz") == "lb"
    assert unit_class("tsp") == "cup"
    assert unit_class("can") == "can"


def test_to_canonical():
    """Canonical conversion factors match the Decision table."""
    assert to_canonical(16, "oz") == 1.0
    assert to_canonical(48, "tsp") == 1.0
    assert to_canonical(3, "lb") == 3.0
    assert to_canonical(5, None) == 5.0


def test_scale_ingredient_none_stays_none():
    """Scaling leaves free-form quantities untouched."""
    assert scale_ingredient(None, 0.5) is None


def test_format_quantity_trims_trailing_zeros():
    """Quantities round to 2 decimals with trailing zeros trimmed."""
    assert format_quantity(3.0) == "3"
    assert format_quantity(1.75) == "1.75"
    assert format_quantity(0.4583) == "0.46"
    assert format_quantity(2.5) == "2.5"


def test_format_list_item_rules():
    """Display format follows the Decision: null qty, 'each', otherwise unit."""
    assert format_list_item("salt", None, None) == "salt"
    assert format_list_item("onions", 3.0, "each") == "3 onions"
    assert format_list_item("chicken breast", 3.0, "lb") == "3 lb chicken breast"
    assert format_list_item("sugar", 0.4583, "cup") == "0.46 cup sugar"
