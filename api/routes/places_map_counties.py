"""
One state's mapped places by county, for the list beside the Maps pins (#5638).

``GET /api/places-map/counties?layer=cameras|crashes|venues&state=AL``
    How many of a layer's places are in each county of one state, most first, counted from the same rows as the map's
    pins and its state totals, so the list adds up to the title (#5103). ``no_county`` is how many have no county on
    record. The count is of what a public list or a volunteer mapped, not of what exists. A relation not published yet
    answers 200 with ``available: false``.
"""

from __future__ import annotations

import time
from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/places-map", tags=["places-map"])
tracer = trace.get_tracer(__name__)

Layer = Literal["cameras", "crashes", "venues"]

_CACHE_TTL_S = 600
_CACHE_MAX = 256
_cache: dict[tuple[str, str], tuple[float, PlacesByCounty]] = {}

# Each filter is the one its layer's state totals use (alpr_camera_points, deadly_crash_points, entertainment_locations).
_FROM: dict[str, str] = {
    "cameras": "alpr_camera p WHERE p.is_listed AND",
    "crashes": "fatal_crash p WHERE",
    "venues": "entertainment_location p WHERE",
}

# A county's id ends in its five-digit Census code ("jefferson_01073"), which the page's county shapes are keyed by.
_SQL = """
    WITH n AS (
        SELECT p.county_jurisdiction_id AS id, count(*) AS n FROM {source} p.state_code = $1 GROUP BY 1
    )
    SELECT n.id, n.n, substring(n.id from '([0-9]{{5}})$') AS county_geoid, j.name
    FROM n LEFT JOIN jurisdictions j ON j.jurisdiction_id = n.id
    ORDER BY n.n DESC, j.name
"""


class CountyPlaces(BaseModel):
    county_geoid: str = Field(description="The county's five-digit Census code.")
    county: str
    places: int


class PlacesByCounty(BaseModel):
    layer: Layer
    state_code: str
    available: bool = False
    total: int = Field(0, description="Every place the map counts in the state.")
    no_county: int = Field(
        0, description="Places in the total with no county on record."
    )
    counties: list[CountyPlaces] = []


def build(layer: Layer, state_code: str, rows) -> PlacesByCounty:
    out = PlacesByCounty(layer=layer, state_code=state_code, available=True)
    for r in rows:
        n = int(r["n"])
        out.total += n
        if r["county_geoid"] and r["name"]:
            out.counties.append(
                CountyPlaces(county_geoid=r["county_geoid"], county=r["name"], places=n)
            )
        else:
            out.no_county += n
    return out


@router.get("/counties", response_model=PlacesByCounty)
async def places_by_county(
    layer: Layer = Query(..., description="Which places."),
    state: str = Query(..., description="2-letter state code."),
) -> PlacesByCounty:
    state_code = _state_code(state)
    if not state_code:
        raise HTTPException(status_code=422, detail="state is required")
    key = (layer, state_code)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("places-map.counties") as span:
        span.set_attribute("places.layer", layer)
        span.set_attribute("places.state", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL.format(source=_FROM[layer]), state_code)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning("places by county: {} is not published yet ({})", layer, exc)
            return PlacesByCounty(layer=layer, state_code=state_code)
        except Exception as exc:
            logger.exception("places by county failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="County counts are unavailable right now."
            ) from exc
        out = build(layer, state_code, rows)
    if len(_cache) >= _CACHE_MAX:
        _cache.clear()
    _cache[key] = (time.monotonic(), out)
    return out
