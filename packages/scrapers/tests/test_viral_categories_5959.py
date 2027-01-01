"""Tests for owner-prioritized viral discovery categories (#5959)."""

from __future__ import annotations

import pytest

from scrapers.youtube.viral_categories import (
    VIRAL_CATEGORIES,
    VIRAL_CATEGORY_SLUGS,
    get_viral_category,
)


def test_five_categories_in_priority_order() -> None:
    assert [(c.slug, c.priority_weight) for c in VIRAL_CATEGORIES] == [
        ("challenging_officials", 10),
        ("development_projects", 9),
        ("humor_unusual", 9),
        ("taxes_spending_salaries", 9),
        ("meeting_confrontations", 9),
    ]
    assert len(VIRAL_CATEGORY_SLUGS) == 5


def test_lookup_and_unknown_category() -> None:
    cat = get_viral_category("challenging_officials")
    assert cat.label == "Residents challenging elected officials"
    assert cat.priority_weight == 10
    with pytest.raises(KeyError):
        get_viral_category("unknown_category")
