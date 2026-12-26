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
from collections import Counter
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
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_PRIVATE_SHELTER_RE = re.compile(
    r"\b("
    r"domestic (?:violence|abuse|crisis)|"
    r"family violence|"
    r"intimate partner|"
    r"partner (?:violence|abuse)|"
    r"dating (?:violence|abuse)|"
    r"spousal abuse|"
    r"battered (?:women|woman|spouse|partner|persons?)|"
    r"abused (?:women|woman)|"
    r"safe ?houses?|"
    r"safe haven|"
    r"sexual assault|"
    r"rape crisis|"
    r"violence (?:crisis|prevention|intervention|shelters?|centers?|centres?|services)|"
    r"women['’]?s (?:crisis|safe)|"
    r"human trafficking|"
    r"trafficking shelter|"
    r"survivors? of (?:domestic|family|sexual|partner|dating)|"
    r"victims? of (?:domestic|family|sexual|partner|dating)|"
    r"dv shelters?|"
    r"abuse shelters?|"
    r"violence shelter"
    r")\b",
    re.IGNORECASE,
)
MAX_LIMIT = 200
MAX_RADIUS_MILES = 100.0


def normalize_shelter_key(
    name: str | None, city: str | None, state_code: str | None
) -> tuple[str, str, str] | None:
    """Normalized (name, city, state_code) key used to propagate withheld status across sources (#5272)."""
    norm_name = _NON_ALNUM_RE.sub(" ", (name or "").lower()).strip()
    norm_city = _NON_ALNUM_RE.sub(" ", (city or "").lower()).strip()
    norm_state = (state_code or "").strip().upper()
    if not norm_name or not norm_city or not norm_state:
        return None
    return (norm_name, norm_city, norm_state)


def is_private_shelter_text(name: str | None, description: str | None = None) -> bool:
    """True when a listing's name or description indicates a confidential/domestic-violence shelter (#5272)."""
    combined = f"{name or ''} {description or ''}".strip()
    return bool(combined and _PRIVATE_SHELTER_RE.search(combined))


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
        where.append("location_withheld IS NOT TRUE")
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


def _shape_resources(rows: list, *, is_radius_search: bool) -> tuple[list[Resource], int]:
    """Read-time defense-in-depth for private shelters (#5272).

    Propagates `location_withheld` across returned listings sharing normalized (name, city, state_code)
    and catches expanded private-shelter names even before a warehouse rebuild. Withheld rows have
    address, where_inside, latitude, longitude and distance_miles scrubbed, and are dropped from radius
    searches so distances/coordinates cannot leak.
    """
    withheld_keys: set[tuple[str, str, str]] = set()
    flagged_ids: set[int] = set()
    for idx, r in enumerate(rows):
        if bool(r["location_withheld"]) or is_private_shelter_text(r["name"], r.get("description")):
            flagged_ids.add(idx)
            key = normalize_shelter_key(r["name"], r["city"], r["state_code"])
            if key is not None:
                withheld_keys.add(key)

    items: list[Resource] = []
    dropped = 0
    for idx, r in enumerate(rows):
        key = normalize_shelter_key(r["name"], r["city"], r["state_code"])
        must_withhold = idx in flagged_ids or (key is not None and key in withheld_keys)
        if must_withhold and is_radius_search:
            dropped += 1
            continue
        item = to_resource(r)
        if must_withhold:
            item = item.model_copy(
                update={
                    "address": None,
                    "where_inside": None,
                    "latitude": None,
                    "longitude": None,
                    "distance_miles": None,
                    "location_withheld": True,
                }
            )
        items.append(item)

    raw_total = int(rows[0]["total"]) if rows else 0
    total = max(0, raw_total - dropped)
    return items, total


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
        items, total = _shape_resources(list(rows), is_radius_search=lat is not None)
        span.set_attribute("resources.total", total)
        note = None
        if not items:
            note = "No listings found here. Call 211 or visit 211.org for local help."
        elif lat is not None:
            note = "Domestic violence shelters keep their location private and aren't shown by distance; search by city or county to see them."
        return Resources(available=True, total=total, items=items, note=note)


class ContinuumOfCare(BaseModel):
    """The local homelessness planning body and HUD's referral contact for it. No staff name is carried."""

    coc_code: str
    coc_name: str
    state_code: str
    contact_title: str | None = None
    contact_phone: str | None = None
    contact_phone_ext: str | None = None
    contact_email: str | None = None
    # The year of the HUD list the contact is from: show it with the contact, which can be out of date.
    contact_year: str | None = None
    share_of_place: float
    source_url: str


class PlaceContinuumOfCare(BaseModel):
    available: bool = False
    continuum_of_care: ContinuumOfCare | None = None


# is_main is at most one row a place. HUD's map has gaps: a place in one has no row, and gets no neighbour's.
_COC_SQL = """
    SELECT c.coc_code, c.coc_name, c.state_code, c.contact_title, c.contact_phone, c.contact_phone_ext, c.contact_email,
           c.contact_year, c.contact_source_url, c.area_source_url, j.share_of_place
    FROM continuum_of_care_jurisdiction j
    JOIN continuum_of_care c ON c.coc_code = j.coc_code
    WHERE j.jurisdiction_id = $1 AND j.is_main
"""


@router.get("/continuum-of-care", response_model=PlaceContinuumOfCare)
async def continuum_of_care(
    jurisdiction_id: str = Query(..., description="A city, county or township jurisdiction_id."),
) -> PlaceContinuumOfCare:
    """The place's Continuum of Care, the local body for homelessness help, with HUD's referral contact (#5239).

    ``available`` is false when HUD's map puts the place in none, or the tables aren't published yet.
    """
    if not _JID_RE.match(jurisdiction_id):
        raise HTTPException(status_code=400, detail="jurisdiction_id is not valid.")
    with tracer.start_as_current_span("homeless-resources.continuum-of-care") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_COC_SQL, jurisdiction_id)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("continuum of care: relation not published yet ({})", e)
            return PlaceContinuumOfCare()
        except Exception as exc:
            logger.exception("continuum of care lookup failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Help listings are unavailable right now.") from exc
    if not rows:
        return PlaceContinuumOfCare()
    r = rows[0]
    return PlaceContinuumOfCare(
        available=True,
        continuum_of_care=ContinuumOfCare(
            coc_code=r["coc_code"],
            coc_name=r["coc_name"],
            state_code=r["state_code"],
            contact_title=r["contact_title"],
            contact_phone=r["contact_phone"],
            contact_phone_ext=r["contact_phone_ext"],
            contact_email=r["contact_email"],
            contact_year=str(r["contact_year"]) if r["contact_year"] is not None else None,
            share_of_place=float(r["share_of_place"]),
            source_url=r["contact_source_url"] or r["area_source_url"],
        ),
    )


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


class ShelterStateCount(BaseModel):
    state_code: str
    shelters: int


class ShelterStates(BaseModel):
    available: bool = False
    total: int = 0
    states: list[ShelterStateCount] = []


# Which shelters are mapped, for the points and their counts alike, so the two always agree (#5250).
_MAPPED_SHELTER = """is_shelter IS TRUE AND location_withheld IS NOT TRUE
      AND latitude IS NOT NULL AND longitude IS NOT NULL"""

# $1 state (or null). Domestic violence shelters (location_withheld) are never selected: their locations stay private.
_SHELTER_POINTS_SQL = f"""
    SELECT resource_id, name, latitude, longitude, state_code, city, address, phone, website_url, source, attribution,
           source_url, location_withheld
    FROM homeless_resource
    WHERE {_MAPPED_SHELTER}
      AND ($1::text IS NULL OR state_code = $1::text)
    ORDER BY state_code, name, resource_id
"""


def _mapped_rows(rows) -> list:
    """The shelter rows the site may show, for the points and their counts alike, so the two always agree (#5103).

    The SQL already leaves withheld rows out; this also drops private shelters by name, and any row sharing a
    normalized (name, city, state_code) with one before a warehouse rebuild (#5272).
    """

    def private(r) -> bool:
        return bool(r["location_withheld"]) or is_private_shelter_text(r["name"])

    withheld_keys = {
        k
        for r in rows
        if private(r)
        if (k := normalize_shelter_key(r["name"], r["city"], r["state_code"])) is not None
    }
    return [
        r
        for r in rows
        if not private(r) and normalize_shelter_key(r["name"], r["city"], r["state_code"]) not in withheld_keys
    ]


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
            for r in _mapped_rows(rows)
        ]
        span.set_attribute("shelters.points", len(items))
        return ShelterPoints(state_code=state_code, available=True, total=len(items), items=items)


@router.get("/shelter-states", response_model=ShelterStates)
async def shelter_states() -> ShelterStates:
    """How many shelters ``/shelter-points`` maps, in all and per state, without sending every point (#5250).

    Shelters that keep their location private are never counted.
    """
    with tracer.start_as_current_span("homeless-resources.shelter-states") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SHELTER_POINTS_SQL, None)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("shelter states: relation not published yet ({})", e)
            return ShelterStates()
        except Exception as exc:
            logger.exception("shelter states failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Shelter counts are unavailable right now.") from exc
        mapped = _mapped_rows(rows)
        by_state = Counter(r["state_code"] for r in mapped if r["state_code"])
        return ShelterStates(
            available=True,
            total=len(mapped),
            states=[
                ShelterStateCount(state_code=code, shelters=n)
                for code, n in sorted(by_state.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
        )
