"""
License plate reader camera points (#2229): every mapped ALPR camera, lean, for a topic map's "Camera locations" layer.

``GET /api/alpr-cameras/points?state=``
    Cameras from ``public.alpr_camera`` (DeFlock on OpenStreetMap, ODbL) that are in DeFlock's newest file, as parallel
    arrays so the national map (about 148,000 cameras) stays small on the wire: ``ids`` (``node/123``), ``lat``, ``lon``,
    and ``brand`` / ``operator`` as indexes into the ``brands`` / ``operators`` lists (-1: not tagged). The page
    clusters them (Leaflet markercluster, as the data explorer's place map does) and credits ``attribution``.
    A relation not published yet answers 200 with ``available: false``.

``GET /api/alpr-cameras/states``
    One row per state: its listed cameras and the mean position of them, for the national map's numbered bubbles (the
    whole country's 148,000 pins are too many to cluster in a browser). A bubble opens the state, whose own pins cluster.
"""

from __future__ import annotations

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


class CameraPoints(BaseModel):
    state_code: str | None = None
    available: bool = False
    total: int = 0
    attribution: str = ATTRIBUTION
    source_url: str = "https://deflock.org/"
    license: str = "ODbL"
    brands: list[str] = []
    operators: list[str] = []
    ids: list[str] = []
    lat: list[float] = []
    lon: list[float] = []
    brand: list[int] = []
    operator: list[int] = []


# $1 state (or null). Only cameras in the newest load: a camera DeFlock dropped is not drawn as standing.
_POINTS_SQL = """
    SELECT camera_id, latitude, longitude, brand, operator
    FROM alpr_camera
    WHERE is_listed
      AND ($1::text IS NULL OR state_code = $1::text)
    ORDER BY camera_id
"""


def _index(value: str | None, names: list[str], seen: dict[str, int]) -> int:
    if not value:
        return -1
    i = seen.get(value)
    if i is None:
        i = seen[value] = len(names)
        names.append(value)
    return i


def build_points(rows, state_code: str | None) -> CameraPoints:
    """Parallel arrays from the rows; coordinates rounded to 5 decimals (about a metre)."""
    out = CameraPoints(state_code=state_code, available=True)
    brand_seen: dict[str, int] = {}
    op_seen: dict[str, int] = {}
    for r in rows:
        out.ids.append(str(r["camera_id"]))
        out.lat.append(round(float(r["latitude"]), 5))
        out.lon.append(round(float(r["longitude"]), 5))
        out.brand.append(_index(r["brand"], out.brands, brand_seen))
        out.operator.append(_index(r["operator"], out.operators, op_seen))
    out.total = len(out.ids)
    return out


@router.get("/points", response_model=CameraPoints)
async def alpr_camera_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> CameraPoints:
    state_code = _state_code(state)
    with tracer.start_as_current_span("alpr-cameras.points") as span:
        span.set_attribute("cameras.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_POINTS_SQL, state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("alpr camera points: relation not published yet ({})", e)
            return CameraPoints(state_code=state_code)
        except Exception as exc:
            logger.exception("alpr camera points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Camera locations are unavailable right now.") from exc
        out = build_points(rows, state_code)
        span.set_attribute("cameras.points", out.total)
        return out


class StateCount(BaseModel):
    state_code: str
    state: str | None = None
    cameras: int
    latitude: float
    longitude: float


class StateCounts(BaseModel):
    available: bool = False
    total: int = 0
    attribution: str = ATTRIBUTION
    states: list[StateCount] = []


_STATES_SQL = """
    SELECT state_code, max(state) AS state, count(*) AS cameras, avg(latitude) AS latitude, avg(longitude) AS longitude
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
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("alpr camera states: relation not published yet ({})", e)
            return StateCounts()
        except Exception as exc:
            logger.exception("alpr camera states failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Camera counts are unavailable right now.") from exc
        states = [
            StateCount(
                state_code=r["state_code"],
                state=r["state"],
                cameras=int(r["cameras"]),
                latitude=round(float(r["latitude"]), 4),
                longitude=round(float(r["longitude"]), 4),
            )
            for r in rows
        ]
        span.set_attribute("cameras.states", len(states))
        return StateCounts(available=True, total=sum(s.cameras for s in states), states=states)
