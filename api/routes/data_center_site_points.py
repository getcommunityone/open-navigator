"""
Data center site points (#2233): every mapped site, lean, for a topic map's "Data center locations" layer.

``GET /api/data-centers/site-points?state=``
    Sites from ``public.data_center_site`` (US Data Center Registry and Epoch AI, CC BY 4.0) with coordinates and a live
    status (operating, under construction, planned), with only what a map marker needs: id, name, status, coordinates,
    operator, state, source and licence. No limit, so the national map can draw every site (about 2,300); ``/sites`` stays
    the full, paged record. A relation not published yet answers 200 with ``available: false``.
"""

from __future__ import annotations

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/data-centers", tags=["data-centers"])
tracer = trace.get_tracer(__name__)


class SitePoint(BaseModel):
    id: str
    name: str
    status: str
    latitude: float
    longitude: float
    operator: str | None = None
    state_code: str | None = None
    source_name: str | None = None
    license: str | None = None
    # For the street map's pin popup (#2279): the place, the street address when the source gives one, the source page.
    city: str | None = None
    address: str | None = None
    source_url: str | None = None


class SitePoints(BaseModel):
    state_code: str | None = None
    available: bool = False
    total: int = 0
    items: list[SitePoint] = []


# $1 state (or null).
_POINTS_SQL = """
    SELECT data_center_site_id, site_name, status, latitude, longitude, operator, state_code, source_name, license,
           city, address, source_url
    FROM data_center_site
    WHERE latitude IS NOT NULL AND longitude IS NOT NULL
      AND status IN ('operating', 'under_construction', 'planned')
      AND ($1::text IS NULL OR state_code = $1::text)
    ORDER BY state_code, site_name
"""


@router.get("/site-points", response_model=SitePoints)
async def data_center_site_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> SitePoints:
    state_code = _state_code(state)
    with tracer.start_as_current_span("data-centers.site-points") as span:
        span.set_attribute("sites.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_POINTS_SQL, state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("data center site points: relation not published yet ({})", e)
            return SitePoints(state_code=state_code)
        except Exception as exc:
            logger.exception("data center site points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Data center locations are unavailable right now.") from exc
        items = [
            SitePoint(
                id=str(r["data_center_site_id"]),
                name=r["site_name"] or "Data center site",
                status=r["status"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                operator=r["operator"],
                state_code=r["state_code"],
                source_name=r["source_name"],
                license=r["license"],
                city=r["city"],
                address=r["address"],
                source_url=r["source_url"],
            )
            for r in rows
        ]
        span.set_attribute("sites.points", len(items))
        return SitePoints(state_code=state_code, available=True, total=len(items), items=items)
