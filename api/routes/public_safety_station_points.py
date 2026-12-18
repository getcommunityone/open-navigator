"""
Fire, EMS and police stations (#4220) for the "Stations" layer of the Fire and EMS and the Police staffing story maps,
clustered on the server like the camera layer (#2308).

``GET /api/public-safety/station-clusters?kind=fire_ems|police&bbox=west,south,east,north&zoom=&state=``
    The stations of that kind in ``public.public_safety_station`` in the visible box, grouped in the database on a Web
    Mercator grid of about 60 screen pixels at ``zoom``. A cell with several stations is one entry in ``clusters`` (its
    count and mean position); a cell with one is one entry in ``points`` with its name, address and the date USGS last
    updated it. A relation not published yet answers 200 with ``available: false``.

``GET /api/public-safety/station-states?kind=fire_ems|police``
    One row per state: its stations of that kind and their bounds, so a state's map opens fitted to them.

Every station is from the USGS National Structures Dataset (The National Map, public domain). USGS keeps fire and EMS
stations under one code, and lists no phone numbers.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.alpr_camera_points import MAX_ZOOM, cell_degrees, parse_bbox
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/public-safety", tags=["public-safety"])
tracer = trace.get_tracer(__name__)

ATTRIBUTION = "U.S. Geological Survey, The National Map: National Structures Dataset"
SOURCE_URL = "https://www.usgs.gov/programs/national-geospatial-program/national-map"
StationKind = Literal["fire_ems", "police"]
# From this zoom in (street level) every site is its own feature.
INDIVIDUAL_ZOOM = 14
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, StationClusters]] = {}


class StationCluster(BaseModel):
    lat: float
    lon: float
    count: int


class StationPoint(BaseModel):
    public_safety_station_id: str
    name: str
    address: str | None = None
    city: str | None = None
    state_code: str | None = None
    zip: str | None = None
    source_updated_on: date | None = None
    lat: float
    lon: float


class StationClusters(BaseModel):
    kind: StationKind = "fire_ems"
    state_code: str | None = None
    available: bool = False
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    clusters: list[StationCluster] = []
    points: list[StationPoint] = []


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null, $7 the station kind. Mercator y keeps cells square on screen.
_CLUSTERS_SQL = """
    SELECT count(*) AS n, avg(latitude) AS lat, avg(longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(public_safety_station_id) END AS public_safety_station_id,
           CASE WHEN count(*) = 1 THEN min(name) END AS name,
           CASE WHEN count(*) = 1 THEN min(address) END AS address,
           CASE WHEN count(*) = 1 THEN min(city) END AS city,
           CASE WHEN count(*) = 1 THEN min(state_code) END AS state_code,
           CASE WHEN count(*) = 1 THEN min(zip) END AS zip,
           CASE WHEN count(*) = 1 THEN min(source_updated_on) END AS source_updated_on
    FROM public_safety_station
    WHERE station_kind = $7
      AND longitude BETWEEN $1 AND $3 AND latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR state_code = $6::text)
    GROUP BY floor(longitude / $5), floor(ln(tan(pi() / 4 + radians(latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""


def build_clusters(
    rows, kind: StationKind, state_code: str | None, zoom: int
) -> StationClusters:
    out = StationClusters(kind=kind, state_code=state_code, available=True, zoom=zoom)
    for r in rows:
        n = int(r["n"])
        lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
        out.total += n
        if n == 1:
            out.points.append(
                StationPoint(
                    public_safety_station_id=r["public_safety_station_id"],
                    name=r["name"],
                    address=r["address"],
                    city=r["city"],
                    state_code=r["state_code"],
                    zip=r["zip"],
                    source_updated_on=r["source_updated_on"],
                    lat=lat,
                    lon=lon,
                )
            )
        else:
            out.clusters.append(StationCluster(lat=lat, lon=lon, count=n))
    return out


def _cell(zoom: int) -> float:
    """Stations sharing one building are separate cells only from street level, so each can be opened."""
    return 1e-7 if zoom >= INDIVIDUAL_ZOOM else cell_degrees(zoom)


@router.get("/station-clusters", response_model=StationClusters)
async def station_clusters(
    kind: Literal["fire_ems", "police"] = Query(..., description="fire_ems or police."),
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> StationClusters:
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    key = (kind, round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("public-safety.clusters") as span:
        span.set_attribute("stations.kind", kind)
        span.set_attribute("stations.state", state_code or "")
        span.set_attribute("stations.zoom", zoom)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    _CLUSTERS_SQL, w, s, e, n, _cell(zoom), state_code, kind
                )
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning(
                "station clusters: relation not published yet ({})", type(exc).__name__
            )
            return StationClusters(kind=kind, state_code=state_code, zoom=zoom)
        except Exception as exc:
            logger.error("station clusters failed: {}", type(exc).__name__)
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Station locations are unavailable right now.",
            ) from exc
        out = build_clusters(rows, kind, state_code, zoom)
        span.set_attribute("stations.features", len(out.clusters) + len(out.points))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class StationStateCount(BaseModel):
    state_code: str
    stations: int
    west: float
    south: float
    east: float
    north: float


class StationStateCounts(BaseModel):
    kind: StationKind = "fire_ems"
    available: bool = False
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL
    states: list[StationStateCount] = []


_STATES_SQL = """
    SELECT state_code, count(*) AS stations,
           min(longitude) AS west, min(latitude) AS south, max(longitude) AS east, max(latitude) AS north
    FROM public_safety_station
    WHERE station_kind = $1
    GROUP BY state_code
    ORDER BY stations DESC
"""


@router.get("/station-states", response_model=StationStateCounts)
async def station_states(
    kind: Literal["fire_ems", "police"] = Query(..., description="fire_ems or police."),
) -> StationStateCounts:
    with tracer.start_as_current_span("public-safety.states") as span:
        span.set_attribute("stations.kind", kind)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_STATES_SQL, kind)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning(
                "station states: relation not published yet ({})", type(e).__name__
            )
            return StationStateCounts(kind=kind)
        except Exception as exc:
            logger.error("station states failed: {}", type(exc).__name__)
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Station counts are unavailable right now.",
            ) from exc
        states = [
            StationStateCount(
                state_code=r["state_code"],
                stations=int(r["stations"]),
                west=round(float(r["west"]), 4),
                south=round(float(r["south"]), 4),
                east=round(float(r["east"]), 4),
                north=round(float(r["north"]), 4),
            )
            for r in rows
        ]
        return StationStateCounts(
            kind=kind,
            available=True,
            total=sum(s.stations for s in states),
            states=states,
        )
