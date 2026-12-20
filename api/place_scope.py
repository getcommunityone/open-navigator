"""
One government, by id: the lookup behind the Your town pages and the exact place filter they use (#4204).

The browse endpoints match a place by part of its name (``city ILIKE '%Tuscaloosa%'``), which is right for a search but
wrong for a page about one government: a town and its county can share a name. A page filters by ``jurisdiction_id``.

``meeting_browse`` carries no place id, so a meeting belongs to a place when its recording does
(``meeting_body_type.jurisdiction_id``), when a decision read from it does (``item_interestingness.jurisdiction_id``),
or when an Archive.org match for the same video does (``meeting_internet_archive.jurisdiction_id``).
A meeting whose place isn't known by id is left out rather than guessed from its name.
"""

from __future__ import annotations

import re
from typing import Any

PLACE_ID_RE = re.compile(r"^[A-Za-z0-9_.'-]{1,120}$")

_COLS = (
    "j.jurisdiction_id, coalesce(j.display_name, j.name) AS name, j.jurisdiction_type, j.state_code, "
    "j.state_name AS state, j.county_name, j.geoid"
)

PLACE_BY_ID_SQL = (
    f"SELECT {_COLS} FROM jurisdictions j WHERE j.jurisdiction_id = $1 OR j.geoid = $1 "
    "ORDER BY (j.jurisdiction_id = $1) DESC, "
    "EXISTS (SELECT 1 FROM weekly_edition e WHERE e.jurisdiction_id = j.jurisdiction_id) DESC, "
    "array_position(ARRAY['city', 'town', 'county', 'school_district'], j.jurisdiction_type::text) NULLS LAST, "
    "j.population DESC NULLS LAST, j.jurisdiction_id LIMIT 1"
)
"""The same order as ``editions.RESOLVE_ID_SQL`` (#3555), so a page and its paper name the same government."""

NAMED_PLACE_WHERE = (
    "j.state_code = {state} AND j.jurisdiction_type IN ('city', 'town', 'county') "
    "AND (lower(j.name) = lower({name}) OR lower(split_part(j.display_name, ' (', 1)) = lower({name}))"
)
"""A place by its everyday name. A city merged with its county is filed under a long legal name ("Nashville-Davidson
metropolitan government (balance)") and shown as "Nashville (Metro Nashville and Davidson County)": both match."""

NAMED_PLACE_ORDER = (
    "(j.jurisdiction_type <> 'county' AND j.is_government) DESC, "
    "CASE j.jurisdiction_type WHEN 'city' THEN 0 WHEN 'town' THEN 1 ELSE 2 END, "
    "j.population DESC NULLS LAST, j.jurisdiction_id"
)
"""A city or town that governs first, then a city, a town, a county (#2895, #2927). In New England a village (a Census
place with no government) often shares its town's name, and the meetings are the town's."""

PLACE_BY_NAME_SQL = (
    f"SELECT {_COLS} FROM jurisdictions j "
    f"WHERE {NAMED_PLACE_WHERE.format(state='$1', name='$2')} ORDER BY {NAMED_PLACE_ORDER} LIMIT 1"
)
"""The same rule as ``favorite_places.resolve_city``."""

COUNTY_OF_SQL = (
    "SELECT DISTINCT county_name, county_fips FROM jurisdiction_county_crosswalk "
    "WHERE geoid = $1 AND county_name IS NOT NULL LIMIT 2"
)


SHARES_CITY_NAME_SQL = (
    "SELECT EXISTS (SELECT 1 FROM jurisdictions j WHERE j.state_code = $1 AND lower(j.name) = lower($2) "
    "AND j.jurisdiction_type = 'city' AND j.is_government)"
)


def place_meeting_ids_sql(param: str) -> str:
    """A subquery of the ``event_meeting_id``s held by the place whose id is bound to ``param`` (for example ``$1``)."""
    return (
        "SELECT pm.event_meeting_id FROM event_meeting pm "
        "JOIN meeting_body_type pb ON pb.video_id = pm.video_id "
        f"WHERE pb.jurisdiction_id = {param} "
        "UNION SELECT pd.analysis_id FROM item_interestingness pi "
        "JOIN event_decision pd ON pd.event_decision_id = pi.event_decision_id "
        f"WHERE pi.jurisdiction_id = {param} AND pd.analysis_id IS NOT NULL "
        "UNION SELECT pm.event_meeting_id FROM event_meeting pm "
        "JOIN meeting_internet_archive pia ON pia.youtube_video_id = pm.video_id "
        f"WHERE pia.jurisdiction_id = {param}"
    )


def clean_place_id(value: str | None) -> str | None:
    """The trimmed id, or None when blank. Raises ValueError for a value no id could have."""
    text = (value or "").strip()
    if not text:
        return None
    if not PLACE_ID_RE.match(text):
        raise ValueError("Invalid jurisdiction_id")
    return text


async def shares_city_name(conn: Any, row: Any) -> bool:
    """
    Whether a town has a city of the same name in its state (Dunkirk, NY has both).

    Some records name a place and carry no id: officials, nonprofits, tax rates. Under a shared name they are the city's,
    so a page about the town leaves them out.
    """
    if row["jurisdiction_type"] != "town" or not row["state_code"]:
        return False
    return bool(await conn.fetchval(SHARES_CITY_NAME_SQL, row["state_code"], row["name"]))


async def place_by_id(conn: Any, place_id: str) -> Any | None:
    """The government a ``jurisdiction_id`` or census geoid names, or None."""
    return await conn.fetchrow(PLACE_BY_ID_SQL, place_id)
