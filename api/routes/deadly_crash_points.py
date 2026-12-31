"""
Deadly road crashes (#4022) for the "Deadly crashes" layer of the Traffic safety map, clustered on the server like the
health center layer (#2960).

``GET /api/traffic-safety/crash-clusters?bbox=west,south,east,north&zoom=&state=``
    The crashes in ``public.fatal_crash`` in the visible box, grouped in the database on a Web Mercator grid of about
    60 screen pixels at ``zoom``. A cell with several crashes is one entry in ``clusters`` (how many crashes and their
    mean position); a cell with one is an entry in ``points`` with the road, the city or county, the month and year,
    how many people died and whether someone outside a moving vehicle was involved. The browser never receives more than
    a few thousand features. A relation not published yet answers 200 with ``available: false``.

``GET /api/traffic-safety/crash-states``
    One row per state: its mapped crashes, the people who died in them, and their bounds, with the years covered.

``GET /api/traffic-safety/streets?state=&city=``
    One town's crashes, counted by where they happened as My block counts them (#5869), grouped by the road the source names, most crashes first, for the topic site's "One street" page.
    Each crash has only its month and year, how many people died and whether someone outside a moving vehicle was involved.

Every crash is from NHTSA's Fatality Analysis Reporting System. Nothing about who was in a crash is in the table, and
the exact day and hour are never served.
"""

from __future__ import annotations

import time

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.alpr_camera_points import MAX_ZOOM, cell_degrees, parse_bbox
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/traffic-safety", tags=["deadly-crashes"])
tracer = trace.get_tracer(__name__)

ATTRIBUTION = "NHTSA, Fatality Analysis Reporting System (FARS)"
SOURCE_URL = (
    "https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars"
)
# From this zoom in (street level) every crash is its own feature.
INDIVIDUAL_ZOOM = 14
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, CrashClusters]] = {}
_NOT_PUBLISHED = (
    asyncpg.exceptions.UndefinedTableError,
    asyncpg.exceptions.UndefinedColumnError,
)


class CrashCluster(BaseModel):
    lat: float
    lon: float
    count: int


class CrashPoint(BaseModel):
    fatal_crash_id: str
    year: str
    month: int | None = None
    deaths: int
    involved_nonmotorist: bool | None = None
    road_name: str | None = None
    city_name: str | None = None
    county_name: str | None = None
    state_code: str
    lat: float
    lon: float


class CrashClusters(BaseModel):
    state_code: str | None = None
    available: bool = False
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    clusters: list[CrashCluster] = []
    points: list[CrashPoint] = []


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null. Mercator y keeps cells square on screen.
# min() of a one-row cell is that row's value.
_CLUSTERS_SQL = """
    SELECT count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           min(fatal_crash_id) AS fatal_crash_id, min(crash_year) AS crash_year, min(crash_month) AS crash_month,
           min(deaths) AS deaths, bool_or(involved_nonmotorist) AS involved_nonmotorist, min(road_name) AS road_name,
           min(city_name) AS city_name, min(county_name) AS county_name, min(state_code) AS state_code
    FROM fatal_crash
    WHERE longitude BETWEEN $1 AND $3 AND latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR state_code = $6::text)
    GROUP BY floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""


def build_clusters(rows, state_code: str | None, zoom: int) -> CrashClusters:
    out = CrashClusters(state_code=state_code, available=True, zoom=zoom)
    for r in rows:
        n = int(r["n"])
        lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
        out.total += n
        if n > 1:
            out.clusters.append(CrashCluster(lat=lat, lon=lon, count=n))
            continue
        out.points.append(
            CrashPoint(
                fatal_crash_id=r["fatal_crash_id"],
                year=str(r["crash_year"]),
                month=r["crash_month"],
                deaths=int(r["deaths"]),
                involved_nonmotorist=r["involved_nonmotorist"],
                road_name=r["road_name"],
                city_name=r["city_name"],
                county_name=r["county_name"],
                state_code=r["state_code"],
                lat=lat,
                lon=lon,
            )
        )
    return out


def _cell(zoom: int) -> float:
    """Crashes at one junction are separate cells only from street level, so each can be opened."""
    return 1e-7 if zoom >= INDIVIDUAL_ZOOM else cell_degrees(zoom)


@router.get("/crash-clusters", response_model=CrashClusters)
async def crash_clusters(
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> CrashClusters:
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    key = (round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("deadly-crashes.clusters") as span:
        span.set_attribute("crashes.state", state_code or "")
        span.set_attribute("crashes.zoom", zoom)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    _CLUSTERS_SQL, w, s, e, n, _cell(zoom), state_code
                )
        except _NOT_PUBLISHED as exc:
            logger.warning("deadly crash clusters: not published yet ({})", exc)
            return CrashClusters(state_code=state_code, zoom=zoom)
        except Exception as exc:
            logger.exception("deadly crash clusters failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Deadly crash locations are unavailable right now.",
            ) from exc
        out = build_clusters(rows, state_code, zoom)
        span.set_attribute("crashes.features", len(out.clusters) + len(out.points))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class CrashStateCount(BaseModel):
    state_code: str
    crashes: int
    deaths: int
    west: float
    south: float
    east: float
    north: float


class CrashStateCounts(BaseModel):
    available: bool = False
    crashes: int = 0
    deaths: int = 0
    first_year: str | None = None
    last_year: str | None = None
    #: NHTSA's newest year, while its numbers can still change; null once every year served is final.
    provisional_year: str | None = None
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    states: list[CrashStateCount] = []


_STATES_SQL = """
    SELECT state_code, count(*) AS crashes, sum(deaths) AS deaths,
           min(longitude) AS west, min(latitude) AS south, max(longitude) AS east, max(latitude) AS north,
           min(crash_year) AS first_year, max(crash_year) AS last_year,
           max(crash_year) FILTER (WHERE NOT is_final) AS provisional_year
    FROM fatal_crash
    GROUP BY state_code
    ORDER BY crashes DESC
"""


@router.get("/crash-states", response_model=CrashStateCounts)
async def crash_states() -> CrashStateCounts:
    with tracer.start_as_current_span("deadly-crashes.states") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_STATES_SQL)
        except _NOT_PUBLISHED as exc:
            logger.warning("deadly crash states: not published yet ({})", exc)
            return CrashStateCounts()
        except Exception as exc:
            logger.exception("deadly crash states failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Deadly crash counts are unavailable right now.",
            ) from exc
        if not rows:
            return CrashStateCounts(available=True)
        states = [
            CrashStateCount(
                state_code=r["state_code"],
                crashes=int(r["crashes"]),
                deaths=int(r["deaths"]),
                west=round(float(r["west"]), 4),
                south=round(float(r["south"]), 4),
                east=round(float(r["east"]), 4),
                north=round(float(r["north"]), 4),
            )
            for r in rows
        ]
        provisional = [r["provisional_year"] for r in rows if r["provisional_year"]]
        return CrashStateCounts(
            available=True,
            crashes=sum(s.crashes for s in states),
            deaths=sum(s.deaths for s in states),
            first_year=str(min(r["first_year"] for r in rows)),
            last_year=str(max(r["last_year"] for r in rows)),
            provisional_year=str(max(provisional)) if provisional else None,
            states=states,
        )


class StreetCrash(BaseModel):
    year: str
    month: int | None = None
    deaths: int
    involved_nonmotorist: bool | None = None


class StreetRoad(BaseModel):
    road_name: str
    crashes: int
    deaths: int
    items: list[StreetCrash] = []


class StreetCrashes(BaseModel):
    state_code: str
    city: str
    available: bool = False
    crashes: int = 0
    deaths: int = 0
    #: Crashes in the town whose road the source doesn't name: counted above, in no road.
    unnamed_crashes: int = 0
    first_year: str | None = None
    last_year: str | None = None
    #: NHTSA's newest year, while its numbers can still change.
    provisional_year: str | None = None
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    roads: list[StreetRoad] = []


# Words a town's name is written both ways with. The source has "SAINT LOUIS" and "ST. LOUIS"; a reader types either.
_CITY_WORDS = (("saint", "st"), ("fort", "ft"), ("mount", "mt"))


def _city_key_sql(value: str) -> str:
    """One town name as it is compared, applied to both sides: whole words shortened, then letters and digits only."""
    expr = f"lower({value})"
    for long, short in _CITY_WORDS:
        expr = f"regexp_replace({expr}, '\\m{long}\\M', '{short}', 'g')"
    return f"regexp_replace({expr}, '[^a-z0-9]', '', 'g')"


# $1 state, $2 city. A crash is the town's when it happened inside its boundary (nearby_place), as My block counts it (#5869):
# the record leaves the city out of some, and writes the next town's on others. A name that is no one city or town of ours is
# matched against the city the record writes. The years are the whole table's: a town with no crash in the last year is still
# covered for it.
_STREETS_SQL = f"""
    WITH span AS (
        SELECT min(crash_year) AS first_year, max(crash_year) AS last_year,
               max(crash_year) FILTER (WHERE NOT is_final) AS provisional_year
        FROM fatal_crash
    ),
    named AS MATERIALIZED (
        SELECT j.jurisdiction_id, j.jurisdiction_type, count(*) OVER (PARTITION BY j.jurisdiction_type) AS same_name
        FROM jurisdictions AS j
        WHERE j.state_code = $1 AND j.jurisdiction_type IN ('city', 'town')
          AND {_city_key_sql("j.name")} = {_city_key_sql("$2::text")}
    ),
    place AS MATERIALIZED (
        SELECT jurisdiction_id FROM named WHERE same_name = 1 ORDER BY jurisdiction_type = 'city' DESC LIMIT 1
    ),
    crash AS (
        SELECT f.* FROM nearby_place AS n
        JOIN fatal_crash AS f ON f.fatal_crash_id = substr(n.nearby_place_id, length('crash:') + 1)
        WHERE n.kind = 'crash'
          AND (n.jurisdiction_id = (SELECT jurisdiction_id FROM place) OR n.town_jurisdiction_id = (SELECT jurisdiction_id FROM place))
        UNION ALL
        SELECT f.* FROM fatal_crash AS f
        WHERE NOT EXISTS (SELECT 1 FROM place) AND f.state_code = $1
          AND {_city_key_sql("f.city_name")} = {_city_key_sql("$2::text")}
    )
    SELECT s.first_year, s.last_year, s.provisional_year,
           c.road_name, c.crash_year, c.crash_month, c.deaths, c.involved_nonmotorist
    FROM span AS s
    LEFT JOIN crash AS c ON true
    ORDER BY c.crash_year DESC, c.crash_month DESC NULLS LAST, c.fatal_crash_id
"""


def build_streets(rows, state_code: str, city: str) -> StreetCrashes:
    out = StreetCrashes(state_code=state_code, city=city, available=True)
    if not rows:
        return out
    years = rows[0]
    for name in ("first_year", "last_year", "provisional_year"):
        setattr(out, name, str(years[name]) if years[name] is not None else None)
    roads: dict[str, StreetRoad] = {}
    for r in rows:
        if r["crash_year"] is None:
            continue
        deaths = int(r["deaths"])
        out.crashes += 1
        out.deaths += deaths
        name = (r["road_name"] or "").strip()
        if not name:
            out.unnamed_crashes += 1
            continue
        road = roads.setdefault(
            name.upper(), StreetRoad(road_name=name, crashes=0, deaths=0)
        )
        road.crashes += 1
        road.deaths += deaths
        road.items.append(
            StreetCrash(
                year=str(r["crash_year"]),
                month=r["crash_month"],
                deaths=deaths,
                involved_nonmotorist=r["involved_nonmotorist"],
            )
        )
    out.roads = sorted(roads.values(), key=lambda x: (-x.crashes, x.road_name))
    return out


@router.get("/streets", response_model=StreetCrashes)
async def streets(
    state: str = Query(..., description="2-letter state code."),
    city: str = Query(..., min_length=1, max_length=120, description="The town."),
) -> StreetCrashes:
    state_code = _state_code(state)
    if not state_code:
        raise HTTPException(status_code=422, detail="state is required.")
    with tracer.start_as_current_span("deadly-crashes.streets") as span:
        span.set_attribute("crashes.state", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_STREETS_SQL, state_code, city.strip())
        except _NOT_PUBLISHED as exc:
            logger.warning("deadly crash streets: not published yet ({})", exc)
            return StreetCrashes(state_code=state_code, city=city)
        except Exception as exc:
            logger.exception("deadly crash streets failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Deadly crash counts are unavailable right now.",
            ) from exc
        return build_streets(rows, state_code, city.strip())
