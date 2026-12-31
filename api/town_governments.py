"""
A town and its own governments (#5831): the town, its county, and the school boards that run the public schools in it.

A reader's "near me" count is held to these and never widens to the state. One lookup, so every number about the same town
counts the same governments (AGENTS.md, "Our numbers always match").

* The county comes from ``jurisdiction_county``, which places every city, town and district in one county. A city can lie in
  several: another is added when ``zip_jurisdiction_overlap`` proves the city has residents there. That holds for New York's
  five and Hoover's two. A small part in a ZIP code that crosses the county line can't be proven (Birmingham's part of Shelby
  County), and the page's info button says so.
* A place with no government of its own (a village inside a town, a community run by its county, a county that is only a
  line on the map) stands for the government that runs it: ``jurisdictions.governing_jurisdiction_id``.
* The school boards are those of the open public schools with an address in the town, the rule of the town's Schools tab
  (``api/routes/place_schools.py``).

Some records name a place and carry no id. Those count when their state and whole name are one of these governments' and no
other government there could be meant: under a shared name they are the city's, never a town's (``place_scope``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import asyncpg
from fastapi import HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id, place_by_id

_MISSING = (
    asyncpg.exceptions.UndefinedTableError,
    asyncpg.exceptions.UndefinedColumnError,
)

TOWN_ID_HELP = (
    "A town's jurisdiction_id (or census geoid): only that town, its county and the school boards of the public schools in "
    "it (#5831). The other place filters are then ignored, and `town` in the answer says which governments were counted."
)


class TownGovernment(BaseModel):
    jurisdiction_id: str
    name: str
    jurisdiction_type: str


class TownGovernments(BaseModel):
    """The town an answer is about and every government it counts."""

    jurisdiction_id: str
    name: str
    state_code: str
    state: str | None = None
    governments: list[TownGovernment] = Field(
        description="The town, each county we know it has residents in, and its school boards. All were looked at; not all have something on record."
    )


@dataclass(frozen=True)
class Town:
    """The governments, and how a record is matched to them. ``ids`` and ``names`` run side by side: a record with no id and
    the state's ``names[i]`` is ``ids[i]``'s. A government whose name could mean another one has None there."""

    served: TownGovernments
    ids: list[str]
    names: list[str | None]

    def match(self, alias: str, params: list[Any]) -> str:
        """SQL for a table with jurisdiction_id, state_code and jurisdiction_name. Appends its three values to ``params``."""
        params += [self.ids, self.served.state_code, self.names]
        i, s, n = len(params) - 2, len(params) - 1, len(params)
        return (
            f"({alias}jurisdiction_id = ANY(${i}::text[]) OR ({alias}jurisdiction_id IS NULL AND {alias}state_code = ${s} "
            f"AND lower(btrim({alias}jurisdiction_name)) = ANY(${n}::text[])))"
        )

    def government(self, params: list[Any]) -> str:
        """SQL for the id of the government a matched record belongs to, with or without an id of its own. For a query whose
        ``params`` end with those ``match`` added."""
        i, n = len(params) - 2, len(params)
        return f"coalesce(jurisdiction_id, (${i}::text[])[array_position(${n}::text[], lower(btrim(jurisdiction_name)))])"


# The column of public_school that holds a place of each kind; a school board has no school board of its own.
_SCHOOL_COLUMN = {
    "city": "jurisdiction_id",
    "town": "jurisdiction_id",
    "county": "county_jurisdiction_id",
}

# A ZIP code that has Z people, P of them in the city and C of them in the county, holds at least P + C - Z people who are in
# both. Above zero, the city has residents in the county: no guess, and nothing is said of the ZIP codes where it isn't.
_CITY_COUNTIES_SQL = """
SELECT DISTINCT c.jurisdiction_id AS id
FROM zip_jurisdiction_overlap p
JOIN zip_jurisdiction_overlap c ON c.zcta = p.zcta AND c.layer = 'county'
WHERE p.layer = 'place' AND p.jurisdiction_id = $1 AND p.population + c.population > p.zip_population
"""

# $1 the town, $2 its school boards, $3 the counties a city is proven to be in, beside the one we file it under. A district is kept whatever the census calls it: a city's own school department is
# "not a government" there and still has a board that meets.
_GOVERNMENTS_SQL = """
WITH near AS (
    SELECT j.jurisdiction_id, j.is_government OR j.jurisdiction_type = 'school_district' AS is_government,
           j.governing_jurisdiction_id, 1 AS place
    FROM jurisdictions j WHERE j.jurisdiction_id = $1
    UNION ALL
    SELECT c.jurisdiction_id, c.is_government, c.governing_jurisdiction_id, 2
    FROM jurisdiction_county jc
    JOIN jurisdictions j ON j.jurisdiction_id = jc.jurisdiction_id AND j.jurisdiction_type IN ('city', 'town')
    JOIN jurisdictions c ON c.geoid = jc.county_geoid AND c.jurisdiction_type = 'county'
    WHERE jc.jurisdiction_id = $1
    UNION ALL
    SELECT c.jurisdiction_id, c.is_government, c.governing_jurisdiction_id, 2
    FROM jurisdictions c WHERE c.jurisdiction_id = ANY($3::text[])
    UNION ALL
    SELECT d.jurisdiction_id, true, NULL, 3 FROM jurisdictions d WHERE d.jurisdiction_id = ANY($2::text[])
),
kept AS (
    SELECT jurisdiction_id, min(place) AS place FROM (
        SELECT jurisdiction_id, place FROM near WHERE is_government
        UNION ALL
        SELECT governing_jurisdiction_id, place FROM near WHERE governing_jurisdiction_id IS NOT NULL
    ) k GROUP BY 1
)
SELECT g.jurisdiction_id, g.jurisdiction_type, lower(btrim(g.name)) AS full_name,
       split_part(coalesce(g.display_name, g.name), ' (', 1) AS name,
       NOT EXISTS (
           SELECT 1 FROM jurisdictions o
           WHERE o.state_code = g.state_code AND o.is_government AND o.jurisdiction_id <> g.jurisdiction_id
             AND lower(o.name) = lower(g.name)
             AND (o.jurisdiction_type = g.jurisdiction_type OR (g.jurisdiction_type = 'town' AND o.jurisdiction_type = 'city'))
       ) AS name_is_its_own
FROM kept JOIN jurisdictions g USING (jurisdiction_id)
ORDER BY kept.place, name, g.jurisdiction_id
"""


async def town_governments(conn: Any, town_id: str) -> Town:
    """The town and its governments. 422 for a value no id could have, 404 for a place we have no record of."""
    try:
        clean = clean_place_id(town_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    place = await place_by_id(conn, clean) if clean else None
    if place is None or not place["state_code"]:
        raise HTTPException(status_code=404, detail="No place matches")
    jid = place["jurisdiction_id"]
    boards: list[str] = []
    if column := _SCHOOL_COLUMN.get(place["jurisdiction_type"]):
        try:
            rows = await conn.fetch(
                f"SELECT DISTINCT school_district_jurisdiction_id AS id FROM public_school "
                f"WHERE {column} = $1 AND school_district_jurisdiction_id IS NOT NULL",
                jid,
            )
            boards = sorted(r["id"] for r in rows)
        except _MISSING as e:
            logger.warning(
                "town governments: public_school isn't published here yet ({}); no school boards",
                e,
            )
    counties: list[str] = []
    if place["jurisdiction_type"] == "city":
        try:
            counties = sorted(
                r["id"] for r in await conn.fetch(_CITY_COUNTIES_SQL, jid)
            )
        except _MISSING as e:
            logger.warning(
                "town governments: zip_jurisdiction_overlap isn't published here yet ({}); one county",
                e,
            )
    rows = await conn.fetch(_GOVERNMENTS_SQL, jid, boards, counties)
    ids: list[str] = []
    names: list[str | None] = []
    for r in rows:
        # "Nashville" is filed under a long legal name: a record may use either.
        own = (
            sorted({r["full_name"], r["name"].strip().lower()})
            if r["name_is_its_own"]
            else [None]
        )
        for name in own:
            ids.append(r["jurisdiction_id"])
            names.append(name)
    return Town(
        served=TownGovernments(
            jurisdiction_id=jid,
            name=place["name"].split(" (", 1)[0],
            state_code=place["state_code"],
            state=place["state"],
            governments=[
                TownGovernment(**{k: r[k] for k in TownGovernment.model_fields})
                for r in rows
            ],
        ),
        ids=ids,
        names=names,
    )
