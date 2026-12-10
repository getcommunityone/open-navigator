"""
License plate reader cameras (#2229) for a topic map's "Camera locations" layer, clustered on the server (#2308).

``GET /api/alpr-cameras/clusters?bbox=west,south,east,north&zoom=&state=`` (#2308)
    The cameras in the visible box, clustered in the database on a Web Mercator grid of about 60 screen pixels at
    ``zoom``: one feature per cell with its count and the mean position of its cameras. A cell holding one camera
    carries its ``id`` (``node/123``), ``brand``, ``operator``, ``facing`` (every way it faces, degrees from north, as
    mapped; #2954), ``mount_type``, its place and county, and ``last_seen`` (the date of DeFlock's newest file that listed
    it) for the camera card. The browser never receives more than a
    few hundred features, whatever the zoom: 148,000 points are too many to send or cluster in a page. Only cameras in
    DeFlock's newest file (``is_listed``) count. A relation not published yet answers 200 with ``available: false``.

``GET /api/alpr-cameras/states``
    One row per state: its listed cameras, their mean position and their bounds, so a state's map opens fitted to its
    cameras without loading them.
"""

from __future__ import annotations

import time

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/alpr-cameras", tags=["alpr-cameras"])
tracer = trace.get_tracer(__name__)

ATTRIBUTION = "© OpenStreetMap contributors · DeFlock"


# Cell size in screen pixels; the map's tiles are 256 px, so a cell is CELL_PX * 360 / (256 * 2^zoom) degrees.
CELL_PX = 60
MAX_ZOOM = 20
# From this zoom in (street level) every camera is its own feature, so cameras at one intersection can be told apart.
INDIVIDUAL_ZOOM = 17
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, CameraClusters]] = {}


class Cluster(BaseModel):
    lat: float
    lon: float
    count: int
    id: str | None = None
    brand: str | None = None
    operator: str | None = None
    facing: list[int] | None = None
    mount_type: str | None = None
    place_name: str | None = None
    county_name: str | None = None
    state_code: str | None = None
    last_seen: str | None = None


class CameraClusters(BaseModel):
    state_code: str | None = None
    available: bool = False
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = "https://deflock.org/"
    license: str = "ODbL"
    clusters: list[Cluster] = []


def cell_degrees(zoom: int) -> float:
    """A grid cell's width in degrees of longitude (and of Mercator y) at ``zoom``; about a centimetre at street level."""
    if zoom >= INDIVIDUAL_ZOOM:
        return 1e-7
    return CELL_PX * 360.0 / (256 * 2**zoom)


def parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    """``west,south,east,north`` in degrees, clamped to the map's range; ValueError when malformed."""
    parts = [float(p) for p in bbox.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox needs four numbers")
    w, s, e, n = parts
    w, e = max(-180.0, min(180.0, w)), max(-180.0, min(180.0, e))
    s, n = max(-85.0, min(85.0, s)), max(-85.0, min(85.0, n))
    if w >= e or s >= n:
        raise ValueError("bbox must be west<east and south<north")
    return w, s, e, n


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null. Mercator y keeps cells square on screen.
_CLUSTERS_SQL = """
    SELECT count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(camera_id) END AS id,
           CASE WHEN count(*) = 1 THEN min(brand) END AS brand,
           CASE WHEN count(*) = 1 THEN min(operator) END AS operator,
           CASE WHEN count(*) = 1 THEN min(facing_degrees) END AS facing,
           CASE WHEN count(*) = 1 THEN min(mount_type) END AS mount_type,
           CASE WHEN count(*) = 1 THEN min(place_name) END AS place_name,
           CASE WHEN count(*) = 1 THEN min(county_name) END AS county_name,
           CASE WHEN count(*) = 1 THEN min(state_code) END AS state_code,
           CASE WHEN count(*) = 1 THEN min(last_seen_at)::date::text END AS last_seen
    FROM alpr_camera
    WHERE is_listed
      AND longitude BETWEEN $1 AND $3 AND latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR state_code = $6::text)
    GROUP BY floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""


def build_clusters(rows, state_code: str | None, zoom: int) -> CameraClusters:
    out = CameraClusters(state_code=state_code, available=True, zoom=zoom)
    for r in rows:
        n = int(r["n"])
        one = n == 1
        facing = r.get("facing") if one else None
        out.clusters.append(
            Cluster(
                lat=round(float(r["lat"]), 5),
                lon=round(float(r["lon"]), 5),
                count=n,
                id=r["id"] if one else None,
                brand=r["brand"] if one else None,
                operator=r["operator"] if one else None,
                facing=[int(d) for d in facing] if facing else None,
                mount_type=r.get("mount_type") if one else None,
                place_name=r.get("place_name") if one else None,
                county_name=r.get("county_name") if one else None,
                state_code=r.get("state_code") if one else None,
                last_seen=r.get("last_seen") if one else None,
            )
        )
        out.total += n
    return out


@router.get("/clusters", response_model=CameraClusters)
async def alpr_camera_clusters(
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> CameraClusters:
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    # Rounded so nearby views share a cache entry; the page pads its box, so edges stay off screen.
    key = (round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("alpr-cameras.clusters") as span:
        span.set_attribute("cameras.state", state_code or "")
        span.set_attribute("cameras.zoom", zoom)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    _CLUSTERS_SQL, w, s, e, n, cell_degrees(zoom), state_code
                )
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning("alpr camera clusters: relation not published yet ({})", exc)
            return CameraClusters(state_code=state_code, zoom=zoom)
        except Exception as exc:
            logger.exception("alpr camera clusters failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="Camera locations are unavailable right now."
            ) from exc
        out = build_clusters(rows, state_code, zoom)
        span.set_attribute("cameras.clusters", len(out.clusters))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class StateCount(BaseModel):
    state_code: str
    state: str | None = None
    cameras: int
    latitude: float
    longitude: float
    west: float
    south: float
    east: float
    north: float


class StateCounts(BaseModel):
    available: bool = False
    total: int = 0
    attribution: str = ATTRIBUTION
    states: list[StateCount] = []


_STATES_SQL = """
    SELECT state_code, max(state) AS state, count(*) AS cameras, avg(latitude) AS latitude, avg(longitude) AS longitude,
           min(longitude) AS west, min(latitude) AS south, max(longitude) AS east, max(latitude) AS north
    FROM alpr_camera
    WHERE is_listed AND state_code IS NOT NULL
    GROUP BY state_code
    ORDER BY cameras DESC
"""


@router.get("/states", response_model=StateCounts)
async def alpr_camera_states() -> StateCounts:
    with tracer.start_as_current_span("alpr-cameras.states") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_STATES_SQL)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("alpr camera states: relation not published yet ({})", e)
            return StateCounts()
        except Exception as exc:
            logger.exception("alpr camera states failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="Camera counts are unavailable right now."
            ) from exc
        states = [
            StateCount(
                state_code=r["state_code"],
                state=r["state"],
                cameras=int(r["cameras"]),
                latitude=round(float(r["latitude"]), 4),
                longitude=round(float(r["longitude"]), 4),
                west=round(float(r["west"]), 4),
                south=round(float(r["south"]), 4),
                east=round(float(r["east"]), 4),
                north=round(float(r["north"]), 4),
            )
            for r in rows
        ]
        span.set_attribute("cameras.states", len(states))
        return StateCounts(
            available=True, total=sum(s.cameras for s in states), states=states
        )
