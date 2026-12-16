"""
Health centers near a ZIP code (#2375).

``GET /api/health-centers/nearby?zip=&limit=&radius_miles=``
    The nearest listings tagged ``health_care`` in ``public.homeless_resource`` around the ZIP's centroid, nearest
    first, in the same ``Resources`` shape as ``/api/homeless-resources`` (with ``distance_miles``). The centroid comes
    from ``public.zip_centroid`` (Census ZCTA gazetteer, public domain; one row per ZCTA, PK ``zip``). A ZIP is an area,
    not the reader's exact location, and it is used for this query only: never stored, logged or put on a span.

Until ``zip_centroid`` is published, the route answers 200 with ``available: false`` and says so; a ZIP the gazetteer
doesn't list answers ``available: true`` with no items and a note, never a guessed point.
"""

from __future__ import annotations

import re

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace

from api.routes.homeless_resources import (
    MAX_LIMIT,
    MAX_RADIUS_MILES,
    Resources,
    _fetch_tolerating_late_columns,
    build_query,
    to_resource,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/health-centers", tags=["health-centers"])
tracer = trace.get_tracer(__name__)

HEALTH_TAG = "health_care"
DEFAULT_LIMIT = 10
DEFAULT_RADIUS_MILES = 25.0
_ZIP_RE = re.compile(r"^\d{5}$")
CENTROID_SQL = "SELECT latitude, longitude FROM zip_centroid WHERE zip = $1"


@router.get("/nearby", response_model=Resources)
async def health_centers_nearby(
    zip: str = Query(
        ..., description="5-digit ZIP code; used for this search only, never stored."
    ),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    radius_miles: float = Query(DEFAULT_RADIUS_MILES, gt=0, le=MAX_RADIUS_MILES),
) -> Resources:
    code = (zip or "").strip()
    if not _ZIP_RE.match(code):
        raise HTTPException(status_code=400, detail="zip must be 5 digits.")
    with tracer.start_as_current_span("health-centers.nearby") as span:
        # Never the ZIP or the point (AGENTS.md, "Our users' data").
        span.set_attribute("resources.by", "zip")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                centroid = await conn.fetchrow(CENTROID_SQL, code)
                if (
                    centroid is None
                    or centroid["latitude"] is None
                    or centroid["longitude"] is None
                ):
                    return Resources(
                        available=True,
                        note="We don't have that ZIP code on record. Try a nearby ZIP, or call 211.",
                    )
                sql, params = build_query(
                    jurisdiction_id=None,
                    state_code=None,
                    lat=float(centroid["latitude"]),
                    lon=float(centroid["longitude"]),
                    radius_miles=radius_miles,
                    tags=[HEALTH_TAG],
                    limit=limit,
                )
                rows = await _fetch_tolerating_late_columns(conn, sql, params)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("health centers nearby: relation not published yet ({})", e)
            return Resources(note="Search by ZIP is not available yet.")
        except Exception as exc:
            logger.exception("health centers nearby failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Health center listings are unavailable right now.",
            ) from exc
        items = [to_resource(r) for r in rows]
        total = int(rows[0]["total"]) if rows else 0
        span.set_attribute("resources.total", total)
        note = (
            None
            if items
            else f"No health centers within {radius_miles:g} miles. Call 211 or visit 211.org."
        )
        return Resources(available=True, total=total, items=items, note=note)
