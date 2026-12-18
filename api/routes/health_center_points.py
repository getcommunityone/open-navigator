"""
Health center locations (#2960) for the "Health center locations" tab of the Access to health care story map,
clustered on the server like the camera layer (#2308).

``GET /api/health/center-clusters?bbox=west,south,east,north&zoom=&state=&kinds=``
    Care locations (#3128) in ``public.care_location`` in the visible box: ``health_center`` (HRSA-funded health
    center sites) and ``hospital`` (HIFLD hospitals). ``kinds`` is a comma list and defaults to ``health_center``, so
    a caller that doesn't ask gets what this route always served. Sites are grouped in the database by kind on a Web
    Mercator grid of about 60 screen pixels at ``zoom``. A cell with several sites of one kind is one entry in
    ``clusters`` (its kind, count and mean position); a cell with one site is one entry in ``points`` with the kind,
    name, address, phone and website as the source publishes them. The browser never receives more than a few
    thousand features, whatever the zoom. Before ``care_location`` is published, health centers are read from
    ``public.homeless_resource`` as before; a relation not published at all answers 200 with ``available: false``.

``GET /api/health/center-states``
    One row per state: its mapped health centers and hospitals and their bounds, so a state's map opens fitted to its
    sites. Before ``care_location`` is published, health centers only (``hospitals`` 0).

Every site and number is from its source: the HRSA Data Warehouse (U.S. Health Resources and Services Administration)
for health centers, HIFLD (Homeland Infrastructure Foundation-Level Data) for hospitals. A site with no coordinates is
not mapped and not counted here.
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

router = APIRouter(prefix="/health", tags=["health-centers"])
tracer = trace.get_tracer(__name__)

ATTRIBUTION = "HRSA Data Warehouse (U.S. Health Resources and Services Administration)"
SOURCE_URL = "https://data.hrsa.gov/data/download"
# Each kind's source credit, in the order a legend lists them.
KIND_SOURCES: dict[str, tuple[str, str]] = {
    "health_center": (ATTRIBUTION, SOURCE_URL),
    "hospital": (
        "HIFLD hospitals (Homeland Infrastructure Foundation-Level Data)",
        "https://www.arcgis.com/home/item.html?id=f36521f6e07f4a859e838f0ad7536898",
    ),
}
KINDS = tuple(KIND_SOURCES)
DEFAULT_KINDS = ("health_center",)
# From this zoom in (street level) every site is its own feature.
INDIVIDUAL_ZOOM = 14
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, HealthCenterClusters]] = {}


class HealthCluster(BaseModel):
    kind: str = "health_center"
    lat: float
    lon: float
    count: int


class HealthCenterPoint(BaseModel):
    resource_id: str
    kind: str = "health_center"
    source: str | None = None
    name: str
    address: str | None = None
    city: str | None = None
    state_code: str | None = None
    zip: str | None = None
    phone: str | None = None
    website_url: str | None = None
    lat: float
    lon: float
    # Hospitals only (#3136): CMS Care Compare OP-18b, the median minutes patients spent in the emergency department
    # before going home, over a past period. Never live; null when CMS reports no figure for the hospital.
    ed_median_minutes: int | None = None
    ed_period_start: str | None = None
    ed_period_end: str | None = None


class KindSource(BaseModel):
    kind: str
    attribution: str
    source_url: str


class HealthCenterClusters(BaseModel):
    state_code: str | None = None
    kinds: list[str] = list(DEFAULT_KINDS)
    available: bool = False
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    sources: list[KindSource] = []
    # Set only when at least one point carries an ER time (#3136).
    ed_attribution: str | None = None
    ed_source_url: str | None = None
    clusters: list[HealthCluster] = []
    points: list[HealthCenterPoint] = []


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null, $7 kinds. Mercator y keeps cells square on screen.
# care_location already leaves out a health center whose location is withheld.
_CLUSTERS_SQL = """
    SELECT kind, count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(care_location_id) END AS resource_id,
           CASE WHEN count(*) = 1 THEN min(source) END AS source,
           CASE WHEN count(*) = 1 THEN min(name) END AS name,
           CASE WHEN count(*) = 1 THEN min(address) END AS address,
           CASE WHEN count(*) = 1 THEN min(city) END AS city,
           CASE WHEN count(*) = 1 THEN min(state_code) END AS state_code,
           CASE WHEN count(*) = 1 THEN min(zip) END AS zip,
           CASE WHEN count(*) = 1 THEN min(phone) END AS phone,
           CASE WHEN count(*) = 1 THEN min(website_url) END AS website_url
    FROM care_location
    WHERE kind = ANY($7::text[])
      AND longitude BETWEEN $1 AND $3 AND latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR state_code = $6::text)
    GROUP BY kind, floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""

# Before care_location is published: health centers only, from homeless_resource (#2960). Same parameters, $7 unused
# but kept so both statements take one argument list.
_LEGACY_CLUSTERS_SQL = """
    SELECT 'health_center' AS kind, count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(resource_id) END AS resource_id,
           CASE WHEN count(*) = 1 THEN 'hrsa' END AS source,
           CASE WHEN count(*) = 1 THEN min(name) END AS name,
           CASE WHEN count(*) = 1 THEN min(address) END AS address,
           CASE WHEN count(*) = 1 THEN min(city) END AS city,
           CASE WHEN count(*) = 1 THEN min(state_code) END AS state_code,
           CASE WHEN count(*) = 1 THEN min(zip) END AS zip,
           CASE WHEN count(*) = 1 THEN min(phone) END AS phone,
           CASE WHEN count(*) = 1 THEN min(website_url) END AS website_url
    FROM homeless_resource
    WHERE resource_type = 'health_center' AND NOT location_withheld
      AND longitude BETWEEN $1 AND $3 AND latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR state_code = $6::text)
      AND 'health_center' = ANY($7::text[])
    GROUP BY floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""


ED_MEASURE = "OP_18b"
ED_ATTRIBUTION = "CMS Care Compare, Timely and Effective Care (OP-18b)"
# The latest period per hospital point. $1 care_location ids, $2 measure.
_ED_TIME_SQL = """
    SELECT DISTINCT ON (care_location_id)
           care_location_id, minutes, period_start, period_end, source_url
    FROM hospital_ed_time
    WHERE care_location_id = ANY($1::text[]) AND measure_id = $2 AND minutes IS NOT NULL
    ORDER BY care_location_id, period_end DESC
"""


def attach_ed_times(out: HealthCenterClusters, rows) -> None:
    """Put each hospital's ER time on its point; a hospital with no row keeps nulls, never zero."""
    by_id = {r["care_location_id"]: r for r in rows}
    for p in out.points:
        r = by_id.get(p.resource_id) if p.kind == "hospital" else None
        if r is None:
            continue
        p.ed_median_minutes = int(r["minutes"])
        p.ed_period_start = r["period_start"].isoformat() if r["period_start"] else None
        p.ed_period_end = r["period_end"].isoformat() if r["period_end"] else None
        if out.ed_attribution is None:
            out.ed_attribution = ED_ATTRIBUTION
            out.ed_source_url = r["source_url"]


async def _fetch_ed_times(pool, out: HealthCenterClusters) -> None:
    ids = [p.resource_id for p in out.points if p.kind == "hospital"]
    if not ids:
        return
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch(_ED_TIME_SQL, ids, ED_MEASURE)
    except (
        asyncpg.exceptions.UndefinedTableError,
        asyncpg.exceptions.UndefinedColumnError,
    ) as exc:
        logger.warning("hospital ER times not published yet ({})", exc)
        return
    attach_ed_times(out, rows)


def parse_kinds(raw: str | None) -> tuple[str, ...]:
    """The asked kinds, in legend order; an unknown kind is a 422 rather than a silently empty map."""
    if raw is None or not raw.strip():
        return DEFAULT_KINDS
    asked = {k.strip().lower() for k in raw.split(",") if k.strip()}
    unknown = sorted(asked - set(KINDS))
    if unknown:
        raise ValueError(
            f"unknown kind(s) {', '.join(unknown)}; use {', '.join(KINDS)}"
        )
    return tuple(k for k in KINDS if k in asked)


def _empty(
    state_code: str | None, zoom: int, kinds: tuple[str, ...]
) -> HealthCenterClusters:
    srcs = [
        KindSource(
            kind=k, attribution=KIND_SOURCES[k][0], source_url=KIND_SOURCES[k][1]
        )
        for k in kinds
    ]
    return HealthCenterClusters(
        state_code=state_code,
        kinds=list(kinds),
        zoom=zoom,
        attribution="; ".join(x.attribution for x in srcs),
        source_url=srcs[0].source_url,
        sources=srcs,
    )


def build_clusters(
    rows, state_code: str | None, zoom: int, kinds: tuple[str, ...] = DEFAULT_KINDS
) -> HealthCenterClusters:
    out = _empty(state_code, zoom, kinds)
    out.available = True
    for r in rows:
        n = int(r["n"])
        lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
        out.total += n
        if n == 1:
            out.points.append(
                HealthCenterPoint(
                    resource_id=r["resource_id"],
                    kind=r.get("kind") or "health_center",
                    source=r.get("source"),
                    name=r["name"],
                    address=r["address"],
                    city=r["city"],
                    state_code=r["state_code"],
                    zip=r["zip"],
                    phone=r["phone"],
                    website_url=r["website_url"],
                    lat=lat,
                    lon=lon,
                )
            )
        else:
            out.clusters.append(
                HealthCluster(
                    kind=r.get("kind") or "health_center", lat=lat, lon=lon, count=n
                )
            )
    return out


def _cell(zoom: int) -> float:
    """Sites sharing one building are separate cells only from street level, so a few can be opened one by one."""
    return 1e-7 if zoom >= INDIVIDUAL_ZOOM else cell_degrees(zoom)


@router.get("/center-clusters", response_model=HealthCenterClusters)
async def health_center_clusters(
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    kinds: str | None = Query(
        None,
        description="Comma list of care location kinds: health_center, hospital. Default health_center.",
    ),
) -> HealthCenterClusters:
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    try:
        asked = parse_kinds(kinds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"kinds: {exc}") from exc
    key = (round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code, asked)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("health-centers.clusters") as span:
        span.set_attribute("health.state", state_code or "")
        span.set_attribute("health.zoom", zoom)
        span.set_attribute("health.kinds", ",".join(asked))
        args = (w, s, e, n, _cell(zoom), state_code, list(asked))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    rows = await conn.fetch(_CLUSTERS_SQL, *args)
                except asyncpg.exceptions.UndefinedTableError as exc:
                    if "health_center" not in asked:
                        raise
                    logger.warning(
                        "care_location not published yet ({}); health centers only", exc
                    )
                    rows = await conn.fetch(_LEGACY_CLUSTERS_SQL, *args)
                    asked = DEFAULT_KINDS
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning(
                "health center clusters: relation not published yet ({})", exc
            )
            return _empty(state_code, zoom, asked)
        except Exception as exc:
            logger.exception("health center clusters failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Health center locations are unavailable right now.",
            ) from exc
        out = build_clusters(rows, state_code, zoom, asked)
        try:
            await _fetch_ed_times(pool, out)
        except (
            asyncpg.PostgresError,
            OSError,
        ) as exc:  # the map still draws without ER times
            logger.warning("hospital ER times failed: {}", exc)
            span.record_exception(exc)
        span.set_attribute("health.features", len(out.clusters) + len(out.points))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class HealthStateCount(BaseModel):
    state_code: str
    centers: int
    hospitals: int = 0
    west: float
    south: float
    east: float
    north: float


class HealthStateCounts(BaseModel):
    available: bool = False
    total: int = 0
    hospitals_total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    states: list[HealthStateCount] = []


_STATES_SQL = """
    SELECT state_code,
           count(*) FILTER (WHERE kind = 'health_center') AS centers,
           count(*) FILTER (WHERE kind = 'hospital') AS hospitals,
           min(longitude) AS west, min(latitude) AS south, max(longitude) AS east, max(latitude) AS north
    FROM care_location
    WHERE kind IN ('health_center', 'hospital') AND state_code IS NOT NULL
      AND latitude IS NOT NULL AND longitude IS NOT NULL
    GROUP BY state_code
    ORDER BY count(*) DESC
"""

# Before care_location is published (#2960): health centers only.
_LEGACY_STATES_SQL = """
    SELECT state_code, count(*) AS centers, 0 AS hospitals,
           min(longitude) AS west, min(latitude) AS south, max(longitude) AS east, max(latitude) AS north
    FROM homeless_resource
    WHERE resource_type = 'health_center' AND NOT location_withheld AND state_code IS NOT NULL
      AND latitude IS NOT NULL AND longitude IS NOT NULL
    GROUP BY state_code
    ORDER BY centers DESC
"""


@router.get("/center-states", response_model=HealthStateCounts)
async def health_center_states() -> HealthStateCounts:
    with tracer.start_as_current_span("health-centers.states") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    rows = await conn.fetch(_STATES_SQL)
                except asyncpg.exceptions.UndefinedTableError as exc:
                    logger.warning(
                        "care_location not published yet ({}); health centers only", exc
                    )
                    rows = await conn.fetch(_LEGACY_STATES_SQL)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("health center states: relation not published yet ({})", e)
            return HealthStateCounts()
        except Exception as exc:
            logger.exception("health center states failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Health center counts are unavailable right now.",
            ) from exc
        states = [
            HealthStateCount(
                state_code=r["state_code"],
                centers=int(r["centers"]),
                hospitals=int(r.get("hospitals") or 0),
                west=round(float(r["west"]), 4),
                south=round(float(r["south"]), 4),
                east=round(float(r["east"]), 4),
                north=round(float(r["north"]), 4),
            )
            for r in rows
        ]
        return HealthStateCounts(
            available=True,
            total=sum(s.centers for s in states),
            hospitals_total=sum(s.hospitals for s in states),
            states=states,
        )
