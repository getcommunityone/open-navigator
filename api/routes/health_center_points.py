"""
Health center locations (#2960) for the "Health center locations" tab of the Access to health care story map,
clustered on the server like the camera layer (#2308).

``GET /api/health/center-clusters?bbox=west,south,east,north&zoom=&state=``
    The HRSA-funded health center sites in ``public.homeless_resource`` (``resource_type = 'health_center'``) in the
    visible box, grouped in the database on a Web Mercator grid of about 60 screen pixels at ``zoom``. A cell with
    several sites is one entry in ``clusters`` (its count and mean position); a cell with one site is one entry in
    ``points`` with the name, address, phone and website as HRSA publishes them. The browser never receives more than
    a few thousand features, whatever the zoom. A relation not published yet answers 200 with ``available: false``.

``GET /api/health/center-states``
    One row per state: its mapped sites and their bounds, so a state's map opens fitted to its sites.

Every site and number is from the HRSA Data Warehouse (U.S. Health Resources and Services Administration); a site HRSA
gives no coordinates for is not mapped and not counted here.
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
# From this zoom in (street level) every site is its own feature.
INDIVIDUAL_ZOOM = 14
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, HealthCenterClusters]] = {}


class HealthCluster(BaseModel):
    lat: float
    lon: float
    count: int


class HealthCenterPoint(BaseModel):
    resource_id: str
    name: str
    address: str | None = None
    city: str | None = None
    state_code: str | None = None
    zip: str | None = None
    phone: str | None = None
    website_url: str | None = None
    lat: float
    lon: float


class HealthCenterClusters(BaseModel):
    state_code: str | None = None
    available: bool = False
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    clusters: list[HealthCluster] = []
    points: list[HealthCenterPoint] = []


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null. Mercator y keeps cells square on screen.
_CLUSTERS_SQL = """
    SELECT count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(resource_id) END AS resource_id,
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
    GROUP BY floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""


def build_clusters(rows, state_code: str | None, zoom: int) -> HealthCenterClusters:
    out = HealthCenterClusters(state_code=state_code, available=True, zoom=zoom)
    for r in rows:
        n = int(r["n"])
        lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
        out.total += n
        if n == 1:
            out.points.append(
                HealthCenterPoint(
                    resource_id=r["resource_id"],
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
            out.clusters.append(HealthCluster(lat=lat, lon=lon, count=n))
    return out


def _cell(zoom: int) -> float:
    """Sites sharing one building are separate cells only from street level, so a few can be opened one by one."""
    return 1e-7 if zoom >= INDIVIDUAL_ZOOM else cell_degrees(zoom)


@router.get("/center-clusters", response_model=HealthCenterClusters)
async def health_center_clusters(
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> HealthCenterClusters:
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    key = (round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("health-centers.clusters") as span:
        span.set_attribute("health.state", state_code or "")
        span.set_attribute("health.zoom", zoom)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    _CLUSTERS_SQL, w, s, e, n, _cell(zoom), state_code
                )
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning(
                "health center clusters: relation not published yet ({})", exc
            )
            return HealthCenterClusters(state_code=state_code, zoom=zoom)
        except Exception as exc:
            logger.exception("health center clusters failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Health center locations are unavailable right now.",
            ) from exc
        out = build_clusters(rows, state_code, zoom)
        span.set_attribute("health.features", len(out.clusters) + len(out.points))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class HealthStateCount(BaseModel):
    state_code: str
    centers: int
    west: float
    south: float
    east: float
    north: float


class HealthStateCounts(BaseModel):
    available: bool = False
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    states: list[HealthStateCount] = []


_STATES_SQL = """
    SELECT state_code, count(*) AS centers,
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
                rows = await conn.fetch(_STATES_SQL)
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
                west=round(float(r["west"]), 4),
                south=round(float(r["south"]), 4),
                east=round(float(r["east"]), 4),
                north=round(float(r["north"]), 4),
            )
            for r in rows
        ]
        return HealthStateCounts(
            available=True, total=sum(s.centers for s in states), states=states
        )
