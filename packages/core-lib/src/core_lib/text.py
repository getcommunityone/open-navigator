"""Small pure text helpers shared across packages.

``slug_snake_case`` lives here (a low-level home) so callers such as
``core_lib.jurisdictions`` and ``scrapers.youtube`` can depend on it without
pointing the dependency arrow upward into ``scrapers``.
"""

from __future__ import annotations

import re

__all__ = ["normalize_place_name", "place_name_sql", "slug_snake_case"]


def slug_snake_case(text: str, *, max_length: int = 64) -> str:
    """Lowercase snake_case for cache directory names (non-alphanumeric → single ``_``)."""
    if not text:
        return "unknown"
    s = str(text).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return (s[:max_length].rstrip("_") or "unknown")


_PLACE_PREFIX = r"^(city|town|village|borough) of "
_PLACE_SUFFIX = r" (city|town|village|borough)$"


def normalize_place_name(name: str) -> str:
    """Lowercase, trim and drop a leading "City of" or trailing " City" style word (#946), so "Jefferson", "City of
    Jefferson" and "Jefferson city" are one place. "Jefferson County" stays distinct: a county is its own scope."""
    cleaned = re.sub(r"\s+", " ", name.strip().lower())
    return re.sub(_PLACE_SUFFIX, "", re.sub(_PLACE_PREFIX, "", cleaned))


def place_name_sql(column: str, param: str) -> str:
    """SQL: ``column``, normalized like ``normalize_place_name``, equals the bound parameter ``param`` (``"$3"`` or
    ``"$3::text"``). A city scope compares whole names, never substrings, so "Tuscaloosa" does not count
    "Tuscaloosa County" (#946, #1171). Bind ``normalize_place_name(city)``."""
    return (
        f"regexp_replace(regexp_replace(lower(btrim({column})), '{_PLACE_PREFIX}', ''), "
        f"'{_PLACE_SUFFIX}', '') = {param}"
    )
