"""What the routes that serve places share about private homes (#5560).

The public views show a home by its Census tract: ``location_is_approximate`` is true, the point is one inside that tract,
the same for every home there, ``area_name`` names it, and every address column is empty. A database published before those columns existed has
neither: ``without_area`` is the same query with "not approximate" in their place, so a route keeps answering until its views
are published again.
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg

_COLUMNS = (
    (re.compile(r"\b\w+\.location_is_approximate\b"), "false"),
    (re.compile(r"\b\w+\.area_name\b"), "NULL::text"),
)


def without_area(sql: str) -> str:
    """``sql`` for a database whose views don't have the two columns yet. They are written with their table's alias."""
    for column, value in _COLUMNS:
        sql = column.sub(value, sql)
    return sql


async def fetch_places(conn: Any, sql: str, *args: Any) -> list[Any]:
    """``conn.fetch``, once more without the two columns when the database doesn't have them."""
    try:
        return await conn.fetch(sql, *args)
    except asyncpg.UndefinedColumnError:
        return await conn.fetch(without_area(sql), *args)

