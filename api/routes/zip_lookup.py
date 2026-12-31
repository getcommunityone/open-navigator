"""GET /api/lookup/zip/{zip}: a ZIP's places from boundary overlap, asking only when it splits (#2927).

Reads ``zip_jurisdiction_overlap`` (one row per ZCTA x jurisdiction, Census 2020 block populations) joined to
``jurisdictions`` for the name, and hands the rows to ``api.zip_lookup.resolve_zip``, which applies the owner's 95%
rule. Resolved unqualified through the connection search_path (public in dev, gold in prod), like the other serving
routes.

- Until the mart is published the answer is ``available: false`` with empty lists, so the site keeps its geocoder
  choices. Nothing is filled in.
- A ZIP with no overlap rows is ``available: true`` with empty lists (the reader's ZIP isn't covered yet).
- The unincorporated part of a ZIP (``layer='place'`` with a county's id) is named "<County> (unincorporated)", so a
  question reads "Tuscaloosa" or "Tuscaloosa County (unincorporated)".
- A row whose jurisdiction has no name in ``jurisdictions`` is left out rather than shown under a made-up name.
- When the ZIP has no special district boundary rows, ``special_districts`` counts the districts listed for each of
  its counties in ``special_districts`` (by the county of the district's mailing address), so the site can link
  "Special districts in <County> (N)" without calling them the reader's own districts. A county with none is left
  out; a database without ``special_districts`` gives an empty list.
- ``districts_by_boundary`` lists the special districts whose boundary holds at least 1% of the ZIP's people (#2928), from
  ``zip_special_district_overlap``. It is never a question: a home is in several districts at once. We hold boundaries
  for only part of CO, TX and WA, so the county links stay beside it and an empty list says nothing about the ZIP.
- Privacy (AGENTS.md): the ZIP is used, never stored, logged or put on a trace span.
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool, name_and_state, split_typed_place
from api.zip_lookup import MIN_CHOICE_SHARE, RESOLVE_SHARE, normalize_zip, resolve_zip

router = APIRouter(prefix="/lookup", tags=["lookup"])
tracer = trace.get_tracer(__name__)

ZIP_OVERLAP_SQL = """
    SELECT o.zcta,
           o.layer,
           o.jurisdiction_id,
           COALESCE(NULLIF(j.display_name, ''), NULLIF(j.name, '')) AS name,
           j.jurisdiction_type,
           j.state_code,
           o.population_share
    FROM zip_jurisdiction_overlap o
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = o.jurisdiction_id
    WHERE o.zcta = $1
"""

# Districts whose boundary holds some of the ZIP's people (#2928). A home is in several at once, so this is a list.
DISTRICTS_BY_BOUNDARY_SQL = """
    SELECT o.jurisdiction_id,
           d.name,
           d.district_function AS function,
           d.state_code,
           o.population_share
    FROM zip_special_district_overlap o
    JOIN special_districts d ON d.jurisdiction_id = o.jurisdiction_id
    WHERE o.zcta = $1 AND o.population_share >= $2
    ORDER BY o.population_share DESC, d.name, o.jurisdiction_id
"""

# Districts listed in a county (by mailing address, not service area), for the "Special districts in <County>" link.
SPECIAL_DISTRICT_COUNT_SQL = """
    SELECT d.county_jurisdiction_id,
           max(d.county_name) AS county_name,
           max(d.state_code) AS state_code,
           count(*)::int AS count
    FROM special_districts d
    WHERE d.county_jurisdiction_id = ANY($1::text[])
    GROUP BY d.county_jurisdiction_id
    HAVING count(*) > 0
    ORDER BY max(d.county_name)
"""


class ResolvedPlace(BaseModel):
    layer: str
    jurisdiction_id: str
    name: str
    state_code: str | None = None


class ZipChoice(BaseModel):
    jurisdiction_id: str
    name: str
    state_code: str | None = None
    label: str  # the name as a button shows it: "Ypsilanti charter township", "Monroe (town)"
    population_share: float


class ZipQuestion(BaseModel):
    layer: str
    choices: list[ZipChoice]


class SpecialDistrictCount(BaseModel):
    """Districts listed in one of the ZIP's counties; a link to browse them, not the reader's own districts."""

    county_jurisdiction_id: str
    county_name: str
    state_code: str
    count: int


class DistrictByBoundary(BaseModel):
    """A special district whose boundary holds some of the ZIP's people. Shares overlap; never a choice to make."""

    jurisdiction_id: str
    name: str
    function: str | None = None
    state_code: str | None = None
    population_share: float
    covers_zip: bool  # at least 95% of the ZIP's people live inside it


class ZipLookupResponse(BaseModel):
    zip: str
    available: bool = (
        True  # False until zip_jurisdiction_overlap is published on this database
    )
    resolved: list[ResolvedPlace] = []
    questions: list[ZipQuestion] = []
    special_districts: list[SpecialDistrictCount] = []
    # Only districts whose boundary we hold (part of CO, TX and WA): an empty list never means the ZIP has none.
    districts_by_boundary: list[DistrictByBoundary] = []


async def _fetch_overlap(zcta: str) -> list[Any] | None:
    """Overlap rows for one ZCTA, or None when the mart (or jurisdictions) isn't published here."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        try:
            return await conn.fetch(ZIP_OVERLAP_SQL, zcta)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning(
                "zip_jurisdiction_overlap not available: {}", type(e).__name__
            )
            return None


async def zip_place_ids(zip_code: str) -> list[str]:
    """The places, counties and school districts ``/lookup/zip`` names for a ZIP, largest share first (#5568).

    A search for a ZIP lists these, so the search and the lookup can't name different places. Empty when we don't
    know the ZIP.
    """
    rows = [r for r in await _fetch_overlap(zip_code) or [] if r["name"]]
    body = resolve_zip(zip_code, rows)
    ids: list[str] = []
    for layer in ("place", "county", "school_district"):
        ids += [r["jurisdiction_id"] for r in body["resolved"] if r["layer"] == layer]
        ids += [c["jurisdiction_id"] for q in body["questions"] if q["layer"] == layer for c in q["choices"]]
    return list(dict.fromkeys(ids))


async def _fetch_district_counts(county_ids: list[str]) -> list[SpecialDistrictCount]:
    """Per-county district counts; empty when ``special_districts`` isn't published here."""
    if not county_ids:
        return []
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(SPECIAL_DISTRICT_COUNT_SQL, county_ids)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("special_districts not available: {}", type(e).__name__)
            return []
    return [
        SpecialDistrictCount(**dict(r))
        for r in rows
        if r["county_jurisdiction_id"] and r["county_name"] and r["state_code"] and r["count"]
    ]


async def _fetch_districts_by_boundary(zcta: str) -> list[DistrictByBoundary]:
    """Districts by boundary, largest share first; empty when the table isn't published here."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(DISTRICTS_BY_BOUNDARY_SQL, zcta, MIN_CHOICE_SHARE)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("zip_special_district_overlap not available: {}", type(e).__name__)
            return []
    return [
        DistrictByBoundary(**dict(r), covers_zip=float(r["population_share"]) >= RESOLVE_SHARE)
        for r in rows
        if r["name"]
    ]


# Where the Census calls the governing county subdivisions townships. In the other states it gives us, they are towns.
_TOWNSHIP_STATES = frozenset({"MI", "MN", "NJ", "PA"})
_SAYS_ITS_KIND = ("town", "township", "plantation")


def _with_label(r: Any) -> dict[str, Any]:
    """The row as a dict, with the name a reader would use and, for a town, a label that tells it from a city.

    - The unincorporated part of a ZIP (layer place, a county's id) is named as such.
    - "Nashville (Metro Nashville and Davidson County)" is "Nashville".
    - A town or township often shares its name with the city or village inside it, so its label says what it is.
    """
    d = dict(r)
    if d.get("layer") != "place":
        return d
    if d.get("jurisdiction_type") == "county":
        d["name"] = f"{d['name']} (unincorporated)"
        return d
    d["name"] = str(d["name"]).split(" (", 1)[0]
    if d.get("jurisdiction_type") == "town" and not d["name"].lower().endswith(_SAYS_ITS_KIND):
        d["label"] = f"{d['name']} township" if d.get("state_code") in _TOWNSHIP_STATES else f"{d['name']} (town)"
    return d


@router.get("/zip/{zip_code}", response_model=ZipLookupResponse)
async def lookup_zip(
    zip_code: str = Path(
        ...,
        description="5-digit ZIP (ZIP+4 accepted; only the first 5 digits are used).",
    ),
) -> ZipLookupResponse:
    """Resolve each layer that one jurisdiction holds (95%+ of the ZIP's population); ask about the rest."""
    try:
        z = normalize_zip(zip_code)
    except ValueError:
        raise HTTPException(status_code=400, detail="A ZIP is 5 digits") from None

    with tracer.start_as_current_span("zip-lookup") as span:
        try:
            rows = await _fetch_overlap(z)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("zip lookup query failed: {}", type(e).__name__)
            raise HTTPException(
                status_code=500, detail="Failed to look up the ZIP"
            ) from None
        if rows is None:
            span.set_attribute("zip_lookup.available", False)
            return ZipLookupResponse(zip=z, available=False)

        named = [_with_label(r) for r in rows if r["name"]]
        span.set_attribute("zip_lookup.rows", len(rows))
        span.set_attribute("zip_lookup.rows_without_name", len(rows) - len(named))
        body = resolve_zip(z, named)
        span.set_attribute("zip_lookup.resolved", len(body["resolved"]))
        span.set_attribute("zip_lookup.questions", len(body["questions"]))
        # No district boundaries for this ZIP: count the districts listed in its counties instead (#2927).
        districts: list[SpecialDistrictCount] = []
        if not any(str(r["layer"]).startswith("special_district") for r in named):
            county_ids = sorted({r["jurisdiction_id"] for r in named if r["layer"] == "county"})
            try:
                districts = await _fetch_district_counts(county_ids)
            except Exception as e:  # noqa: BLE001 - the link is extra; the lookup still answers
                span.record_exception(e)
                logger.error("special district count failed: {}", type(e).__name__)
        span.set_attribute("zip_lookup.special_district_counties", len(districts))
        by_boundary: list[DistrictByBoundary] = []
        try:
            by_boundary = await _fetch_districts_by_boundary(z)
        except Exception as e:  # noqa: BLE001 - the list is extra; the lookup still answers
            span.record_exception(e)
            logger.error("districts by boundary failed: {}", type(e).__name__)
        span.set_attribute("zip_lookup.districts_by_boundary", len(by_boundary))
        return ZipLookupResponse(**body, special_districts=districts, districts_by_boundary=by_boundary)


# A post office name with no government of its own, and the government its people live under (#5825).
COMMUNITY_SQL = """
    SELECT c.community_name AS name,
           c.state_code,
           c.state,
           c.jurisdiction_id,
           split_part(COALESCE(NULLIF(j.display_name, ''), j.name), ' (', 1) AS government
    FROM community_place c
    JOIN jurisdictions j ON j.jurisdiction_id = c.jurisdiction_id
    WHERE (c.name_key LIKE $1 || '%'
           AND ($2 = '' OR starts_with(lower(c.state_code), $2) OR starts_with(lower(c.state), $2)))
       OR (c.name_key = $3 AND c.state_code = $4)
    ORDER BY (c.name_key = $1 OR c.name_key = $3) DESC, c.name_key, c.state_code
    LIMIT $5
"""

_SHORT_WORDS = {"st": "saint", "mt": "mount", "ft": "fort"}


def community_key(name: str) -> str:
    """A name as ``community_place.name_key`` holds it (macros/place_name_key.sql): "St. Clair" is saintclair."""
    words = re.sub(r"\b(st|mt|ft)\b", lambda m: _SHORT_WORDS[m.group(1)], (name or "").lower())
    return re.sub(r"[^a-z0-9]", "", words)


class Community(BaseModel):
    name: str
    state_code: str
    state: str | None = None
    jurisdiction_id: str  # the government its people live under, whose page opens
    government: str


class CommunityLookupResponse(BaseModel):
    available: bool = True  # False until community_place is published on this database
    items: list[Community] = []


@router.get("/community", response_model=CommunityLookupResponse)
async def lookup_community(
    q: str = Query(..., min_length=2, max_length=80, description="A place name, whole or still being typed: buhl, 'buhl, al', 'buhl alabama'"),
    limit: int = Query(5, ge=1, le=20),
) -> CommunityLookupResponse:
    """Communities with a post office and no government of their own, each with the government its people live under."""
    name, region = split_typed_place(q)
    whole = name_and_state(q)
    key = community_key(name)
    if len(key) < 2:
        return CommunityLookupResponse()
    with tracer.start_as_current_span("community-lookup") as span:
        pool = await get_db_pool()
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    COMMUNITY_SQL, key, region, community_key(whole[0]) if whole else "", whole[1] if whole else "", limit
                )
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("community_place not available: {}", type(e).__name__)
            return CommunityLookupResponse(available=False)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("community lookup query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to look up the community") from None
        span.set_attribute("community_lookup.rows", len(rows))
        return CommunityLookupResponse(items=[Community(**dict(r)) for r in rows if r["government"]])
