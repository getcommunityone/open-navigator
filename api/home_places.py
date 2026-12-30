"""What the routes that serve places share about private homes (#5560).

The public views show a home by its Census tract: ``location_is_approximate`` is true, the point is one inside that tract,
the same for every home there, ``area_name`` names it, and every address column is empty. A database published before those
columns existed has neither, and nothing in it says which address is a home. Until its views are published again,
``without_area`` is the same query over only the places with no number in their text, the rule the public views have for a
place nobody has checked.
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg
from loguru import logger

_COLUMNS = (
    (re.compile(r"\b\w+\.location_is_approximate\b"), "false"),
    (re.compile(r"\b\w+\.area_name\b"), "NULL::text"),
)
#: Each view with its address columns, and the alias a query gives it.
_VIEWS = {
    "event_place_geocoded": "place_id, raw_text, normalized_address, street_address, geocode_query",
    "decision_place_label": "place_id, place_label",
}
_VIEW = re.compile(rf"\b(from|join)\s+({'|'.join(_VIEWS)})\s+(?=\w)", re.IGNORECASE)


def without_area(sql: str) -> str:
    """``sql`` for a database whose views don't have the two columns yet. They are written with their table's alias."""
    logger.warning("the public views have no home areas yet, so places with a number in their address are left out")
    sql = _VIEW.sub(lambda m: f"{m[1]} (SELECT * FROM {m[2]} WHERE concat_ws(' ', {_VIEWS[m[2].lower()]}) !~ '[0-9]') ", sql)
    for column, value in _COLUMNS:
        sql = column.sub(value, sql)
    return sql


async def fetch_places(conn: Any, sql: str, *args: Any) -> list[Any]:
    """``conn.fetch``, once more without the two columns when the database doesn't have them."""
    try:
        return await conn.fetch(sql, *args)
    except asyncpg.UndefinedColumnError:
        return await conn.fetch(without_area(sql), *args)

