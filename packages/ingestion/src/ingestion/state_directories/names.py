"""Anchor-text normalization for matching directory links to jurisdictions (#2538).

Python mirror of the SQL in ``dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql``.
"""

from __future__ import annotations

import re

_PREFIX = re.compile(
    r"^(city|town|village|county|borough|township|municipality|parish) of "
)
_SUFFIX = re.compile(r" (county|parish|borough|city|town|village|municipality)$")


def normalize_name(text: str) -> tuple[str, str | None]:
    """Return ``(name_key, kind_hint)``; hint is ``county``, ``city`` or None."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", re.sub(r"[.']", "", text.lower()))
    hint = None
    if re.search(r"(^| )(county|parish)( |$)", cleaned):
        hint = "county"
    elif re.search(r"^(city|town|village) of | (city|town|village)$", cleaned):
        hint = "city"
    core = _SUFFIX.sub("", _PREFIX.sub("", cleaned.strip()))
    return core.replace(" ", ""), hint
