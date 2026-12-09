"""``GET /api/job-resources/points?state=`` (#2709): American Job Centers for the Jobs and workforce map.

Rows from ``public.job_resource`` (U.S. Department of Labor / CareerOneStop), placed by our own geocoding of the public
address (Census, then OpenStreetMap Nominatim). A center that wasn't matched has no point and is never returned or
counted. Only center-level fields are served. A relation not published yet answers 200 with ``available: false``.
"""

from __future__ import annotations

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/job-resources", tags=["job-resources"])
tracer = trace.get_tracer(__name__)

SOURCE_NAME = "U.S. Department of Labor, CareerOneStop"
SOURCE_URL = "https://www.careeronestop.org/Developers/Data/comprehensive-and-affiliate-american-job-centers.aspx"
GEOCODING_CREDIT = "Geocoding © OpenStreetMap contributors"
GEOCODING_URL = "https://www.openstreetmap.org/copyright"


class JobResourcePoint(BaseModel):
    resource_id: str
    name: str
    resource_type: str
    city: str | None = None
    state_code: str | None = None
    latitude: float
    longitude: float
    phone: str | None = None
    website_url: str | None = None
    address: str | None = None
    # census_batch or nominatim; a nominatim point needs the OpenStreetMap credit.
    geocode_source: str | None = None


class JobResourceSource(BaseModel):
    name: str = SOURCE_NAME
    url: str = SOURCE_URL
    source_updated_at: str | None = None
    # How many of the points were placed by OpenStreetMap Nominatim: when above zero, credit OpenStreetMap.
    osm_geocoded: int = 0
    geocoding_credit: str = GEOCODING_CREDIT
    geocoding_url: str = GEOCODING_URL


class JobResourcePoints(BaseModel):
    state_code: str | None = None
    available: bool = False
    total: int = 0
    points: list[JobResourcePoint] = []
    source: JobResourceSource = JobResourceSource()


_SQL = """
    SELECT resource_id, name, resource_type, city, state_code, latitude, longitude, phone, website_url,
           address_line1, address_line2, zip, geocode_source, source_updated_at
    FROM job_resource
    WHERE latitude IS NOT NULL AND longitude IS NOT NULL
      AND ($1::text IS NULL OR state_code = $1::text)
    ORDER BY state_code, name, resource_id
"""


def _address(r) -> str | None:
    street = ", ".join(p for p in (r["address_line1"], r["address_line2"]) if p)
    place = " ".join(p for p in (r["state_code"], r["zip"]) if p)
    return ", ".join(p for p in (street, r["city"], place) if p) or None


@router.get("/points", response_model=JobResourcePoints)
async def job_resource_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> JobResourcePoints:
    """Every placed American Job Center, lean, for the map's "Job centers" layer. No limit (about 2,000 in total)."""
    state_code = _state_code(state)
    with tracer.start_as_current_span("job-resources.points") as span:
        span.set_attribute("job_resources.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("job resource points: relation not published yet ({})", e)
            return JobResourcePoints(state_code=state_code)
        except Exception as exc:
            logger.exception("job resource points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Job center locations are unavailable right now.") from exc
        points = [
            JobResourcePoint(
                resource_id=str(r["resource_id"]),
                name=r["name"] or "American Job Center",
                resource_type=r["resource_type"],
                city=r["city"],
                state_code=r["state_code"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                phone=r["phone"],
                website_url=r["website_url"],
                address=_address(r),
                geocode_source=r["geocode_source"],
            )
            for r in rows
        ]
        dates = [r["source_updated_at"] for r in rows if r["source_updated_at"]]
        source = JobResourceSource(
            source_updated_at=max(dates).isoformat() if dates else None,
            osm_geocoded=sum(1 for r in rows if r["geocode_source"] == "nominatim"),
        )
        span.set_attribute("job_resources.points", len(points))
        return JobResourcePoints(state_code=state_code, available=True, total=len(points), points=points, source=source)
