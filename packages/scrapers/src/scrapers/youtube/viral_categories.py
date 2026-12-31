"""Owner-prioritized categories for automatically identifying candidate viral meeting reels (#5959).

The ``priority_weight`` values (1–10) are the owner's internal prioritization assessment for ranking
candidate segments during automated discovery. They are **never** displayed on the public site as
measured ratings, statistics, or claims (``CLAUDE.md``, "No Fabricated Data").
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ViralCategory:
    slug: str
    label: str
    priority_weight: int


VIRAL_CATEGORIES: tuple[ViralCategory, ...] = (
    ViralCategory(
        slug="challenging_officials",
        label="Residents challenging elected officials",
        priority_weight=10,
    ),
    ViralCategory(
        slug="development_projects",
        label="Controversial development projects",
        priority_weight=9,
    ),
    ViralCategory(
        slug="humor_unusual",
        label="Humor and unusual public comments",
        priority_weight=9,
    ),
    ViralCategory(
        slug="taxes_spending_salaries",
        label="Taxes, spending and government salaries",
        priority_weight=9,
    ),
    ViralCategory(
        slug="meeting_confrontations",
        label="Unexpected meeting confrontations",
        priority_weight=9,
    ),
)

VIRAL_CATEGORY_SLUGS: frozenset[str] = frozenset(c.slug for c in VIRAL_CATEGORIES)
_BY_SLUG: dict[str, ViralCategory] = {c.slug: c for c in VIRAL_CATEGORIES}


def get_viral_category(slug: str) -> ViralCategory:
    """Return the category metadata for ``slug``, raising ``KeyError`` if unknown."""
    return _BY_SLUG[slug]
