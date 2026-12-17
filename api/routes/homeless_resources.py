"""
Help near a place: shelters, food pantries, health centers and benefit offices (#2289, for the help agent #2294).

``GET /api/homeless-resources?jurisdiction_id=&state=&lat=&lon=&radius_miles=&tag=&limit=``
    Rows from ``public.homeless_resource`` (HomelessShelterDirectory.org, HRSA health centers and Feed America's
    open HSDS food directory; each row names its source and credit in ``attribution``).

    Filter by one place: ``jurisdiction_id`` (a city or county: rows whose city, county or jurisdiction is it), or
    ``lat``/``lon`` with ``radius_miles`` (nearest first, with ``distance_miles``), or ``state``. ``tag`` narrows
    to a service (``shelter``, ``food_pantry``, ``women``, ``pets_allowed``, ``health_care``,
    ``transitional_housing``, ``benefits_help`` and the other ``service_tags``); repeat it to require several.

    Domestic violence shelters have no street address or coordinates (``location_withheld``): they are returned
    for a ``jurisdiction_id`` or ``state`` search, with their phone, never for a radius search, and never with a
    distance.

    Privacy: ``lat``/``lon`` are used for this query only. They are not stored, logged or put on a trace span.
    A relation not published yet answers 200 with ``available: false``; no listing is ever invented.
"""

from __future__ import annotations

import re
from typing import Annotated

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/homeless-resources", tags=["homeless-resources"])
tracer = trace.get_tracer(__name__)

_TAG_RE = re.compile(r"^[a-z_]{2,40}$")
_JID_RE = re.compile(r"^[A-Za-z0-9_:.\-]{1,120}$")
MAX_LIMIT = 200
MAX_RADIUS_MILES = 100.0


class Resource(BaseModel):
    resource_id: str
    name: str
    resource_type: str | None = None
    service_tags: list[str] = []
    address: str | None = None
    # Where inside the building, as the source wrote it in the address ("Suite 201", "2nd Floor"); null when it
    # names none (#2581).
    where_inside: str | None = None
    city: str | None = None
    state_code: str | None = None
    zip: str | None = None
    phone: str | None = None
    website_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    location_withheld: bool = False
    distance_miles: float | None = None
    jurisdiction_id: str | None = None
    # #2319: the organization is faith-based by its name (true), or unknown (null; never false). A neutral label
    # only: results are never ordered or filtered by it.
    is_faith_based: bool | None = None
    # The named network it belongs to ("Catholic Charities"); null when none is named.
    faith_affiliation: str | None = None
    source: str
    source_url: str
    attribution: str
    as_of: str | None = None


class Resources(BaseModel):
    available: bool = False
    total: int = 0
    items: list[Resource] = []
    note: str | None = None


# Great-circle distance in miles (haversine; 3958.8 = Earth's radius in miles). $1 lat, $2 lon.
_DIST = (
    "3958.8 * 2 * asin(sqrt(power(sin(radians(latitude - $1::float8) / 2), 2) + cos(radians($1::float8)) "
    "* cos(radians(latitude)) * power(sin(radians(longitude - $2::float8) / 2), 2)))"
)

_COLS = """
    resource_id, name, resource_type, service_tags, address, where_inside, city, state_code, zip, phone, website_url,
    latitude, longitude, location_withheld, jurisdiction_id, is_faith_based, faith_affiliation, source, source_url,
    attribution, last_updated_at
"""

# Columns a served copy built before them may lack; the search serves the rest with these null (#2581, #2319).
_LATE_COLUMNS = {
    "where_inside": "NULL::text AS where_inside",
    "is_faith_based": "NULL::boolean AS is_faith_based",
    "faith_affiliation": "NULL::text AS faith_affiliation",
}


def build_query(
    *,
    jurisdiction_id: str | None,
    state_code: str | None,
    lat: float | None,
    lon: float | None,
    radius_miles: float,
    tags: list[str],
    limit: int,
    place_of_worship: bool = False,
) -> tuple[str, list]:
    """SQL and parameters for one search. Exactly one of jurisdiction / point / state must be given."""
    params: list = []
    where: list[str] = []
    order = "name, resource_id"
    dist_col = "null::float8 AS distance_miles"
    if lat is not None and lon is not None:
        params += [lat, lon, radius_miles]
        dist_col = f"{_DIST} AS distance_miles"
        # A cheap bounding box first (1 degree of latitude is about 69 miles), then the exact distance.
        where.append("latitude BETWEEN $1 - $3 / 69.0 AND $1 + $3 / 69.0")
        where.append(f"{_DIST} <= $3")
        order = "distance_miles, resource_id"
    elif jurisdiction_id:
        params.append(jurisdiction_id)
        n = len(params)
        where.append(
            f"(jurisdiction_id = ${n} OR county_jurisdiction_id = ${n} OR place_jurisdiction_id = ${n})"
        )
    elif state_code:
        params.append(state_code)
        where.append(f"state_code = ${len(params)}")
    else:
        raise HTTPException(
            status_code=400, detail="Give jurisdiction_id, lat and lon, or state."
        )
    if tags:
        params.append(tags)
        where.append(f"service_tags @> ${len(params)}::text[]")
    if place_of_worship:
        # #4319: A to Z, every faith alike. A withheld location (a domestic violence shelter) is never tied to one.
        where.append("is_place_of_worship AND NOT location_withheld")
        order = "lower(name), resource_id"
    params.append(limit)
    sql = (
        f"SELECT {_COLS}, {dist_col}, count(*) OVER () AS total FROM homeless_resource "
        f"WHERE {' AND '.join(where)} ORDER BY {order} LIMIT ${len(params)}"
    )
    return sql, params


async def _fetch_tolerating_late_columns(conn, sql: str, params: list):
    """Run the search; a served copy built before a late column (``_LATE_COLUMNS``) serves the rest with it null."""
    for _ in range(len(_LATE_COLUMNS) + 1):
        try:
            return await conn.fetch(sql, *params)
        except asyncpg.exceptions.UndefinedColumnError as e:
            col = next((c for c in _LATE_COLUMNS if f'"{c}"' in str(e) and f"{c}," in sql), None)
            if col is None:
                raise
            sql = sql.replace(f"{col},", f"{_LATE_COLUMNS[col]},", 1)
    return await conn.fetch(sql, *params)


def to_resource(r) -> Resource:
    dist = r["distance_miles"]
    return Resource(
        resource_id=r["resource_id"],
        name=r["name"],
        resource_type=r["resource_type"],
        service_tags=list(r["service_tags"] or []),
        address=r["address"],
        where_inside=r.get("where_inside"),
        city=r["city"],
        state_code=r["state_code"],
        zip=r["zip"],
        phone=r["phone"],
        website_url=r["website_url"],
        latitude=r["latitude"],
        longitude=r["longitude"],
        location_withheld=bool(r["location_withheld"]),
        distance_miles=round(float(dist), 1) if dist is not None else None,
        jurisdiction_id=r["jurisdiction_id"],
        is_faith_based=r.get("is_faith_based"),
        faith_affiliation=r.get("faith_affiliation"),
        source=r["source"],
        source_url=r["source_url"],
        attribution=r["attribution"],
        as_of=r["last_updated_at"].date().isoformat()
        if r["last_updated_at"] is not None
        else None,
    )


@router.get("", response_model=Resources)
async def homeless_resources(
    jurisdiction_id: str | None = Query(
        None, description="A city or county jurisdiction_id."
    ),
    state: str | None = Query(None, description="2-letter state code."),
    lat: float | None = Query(
        None,
        ge=-90,
        le=90,
        description="Latitude; used for this search only, never stored.",
    ),
    lon: float | None = Query(
        None,
        ge=-180,
        le=180,
        description="Longitude; used for this search only, never stored.",
    ),
    radius_miles: float = Query(
        10.0, gt=0, le=MAX_RADIUS_MILES, description="With lat/lon: how far to look."
    ),
    tag: Annotated[
        list[str] | None,
        Query(description="Service tag(s) every result must have, e.g. food_pantry."),
    ] = None,
    place_of_worship: bool = Query(
        False,
        description="Only listings at a place of worship of any faith, A to Z (#4319). `available` is false on a "
        "served copy built before the flag.",
    ),
    limit: int = Query(50, ge=1, le=MAX_LIMIT),
) -> Resources:
    state_code = _state_code(state)
    if (lat is None) != (lon is None):
        raise HTTPException(
            status_code=400, detail="Give both lat and lon, or neither."
        )
    if jurisdiction_id is not None and not _JID_RE.match(jurisdiction_id):
        raise HTTPException(status_code=400, detail="jurisdiction_id is not valid.")
    tags = sorted({t.strip().lower() for t in (tag or []) if t and t.strip()})
    if any(not _TAG_RE.match(t) for t in tags):
        raise HTTPException(
            status_code=400, detail="tag must be lowercase letters and underscores."
        )
    sql, params = build_query(
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        lat=lat,
        lon=lon,
        radius_miles=radius_miles,
        tags=tags,
        limit=limit,
        place_of_worship=place_of_worship,
    )
    with tracer.start_as_current_span("homeless-resources.search") as span:
        # The filter kind only: never the coordinates (AGENTS.md, "Our users' data").
        span.set_attribute(
            "resources.by",
            "point"
            if lat is not None
            else "jurisdiction"
            if jurisdiction_id
            else "state",
        )
        span.set_attribute("resources.tags", ",".join(tags))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await _fetch_tolerating_late_columns(conn, sql, params)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("homeless resources: relation not published yet ({})", e)
            return Resources(note="Not available yet.")
        except Exception as exc:
            logger.exception("homeless resources search failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="Help listings are unavailable right now."
            ) from exc
        items = [to_resource(r) for r in rows]
        total = int(rows[0]["total"]) if rows else 0
        span.set_attribute("resources.total", total)
        note = None
        if not items:
            note = "No listings found here. Call 211 or visit 211.org for local help."
        elif lat is not None:
            note = "Domestic violence shelters keep their location private and aren't shown by distance; search by city or county to see them."
        return Resources(available=True, total=total, items=items, note=note)


class ShelterPoint(BaseModel):
    id: str
    name: str
    latitude: float
    longitude: float
    state_code: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    website_url: str | None = None
    source: str
    attribution: str
    source_url: str | None = None


class ShelterPoints(BaseModel):
    state_code: str | None = None
    available: bool = False
    total: int = 0
    items: list[ShelterPoint] = []


# $1 state (or null). Domestic violence shelters (location_withheld) are never selected: their locations stay private.
_SHELTER_POINTS_SQL = """
    SELECT resource_id, name, latitude, longitude, state_code, city, address, phone, website_url, source, attribution,
           source_url, location_withheld
    FROM homeless_resource
    WHERE is_shelter IS TRUE AND location_withheld IS NOT TRUE
      AND latitude IS NOT NULL AND longitude IS NOT NULL
      AND ($1::text IS NULL OR state_code = $1::text)
    ORDER BY state_code, name, resource_id
"""


@router.get("/shelter-points", response_model=ShelterPoints)
async def shelter_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> ShelterPoints:
    """Every mapped shelter, lean, for the homelessness story map's "Shelter locations" layer (#2675).

    No limit, as with ``/api/data-centers/site-points``. Domestic violence shelters (``location_withheld``) are never
    returned and never counted. A relation not published yet answers 200 with ``available: false``.
    """
    state_code = _state_code(state)
    with tracer.start_as_current_span("homeless-resources.shelter-points") as span:
        span.set_attribute("shelters.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SHELTER_POINTS_SQL, state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("shelter points: relation not published yet ({})", e)
            return ShelterPoints(state_code=state_code)
        except Exception as exc:
            logger.exception("shelter points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Shelter locations are unavailable right now.") from exc
        items = [
            ShelterPoint(
                id=str(r["resource_id"]),
                name=r["name"] or "Shelter",
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                state_code=r["state_code"],
                city=r["city"],
                address=r["address"],
                phone=r["phone"],
                website_url=r["website_url"],
                source=r["source"],
                attribution=r["attribution"],
                source_url=r["source_url"],
            )
            # The SQL already leaves withheld rows out; this guards the response if a row ever slips through.
            for r in rows
            if not r["location_withheld"]
        ]
        span.set_attribute("shelters.points", len(items))
        return ShelterPoints(state_code=state_code, available=True, total=len(items), items=items)
