"""``GET /api/jobs?jurisdiction_id=&state=&limit=`` (#2356): where to get job help near a place.

``find_help(need=jobs)`` needs job help for one place. Decision (coordinator, 2026-12-15, on #2356): the rows are the
American Job Centers in ``public.job_resource`` (U.S. Department of Labor / CareerOneStop), not ``job_claim``, which
holds what speakers said a data center would bring and is not a job listing.

- ``jurisdiction_id``: the centers nearest the place's centroid (``public.jurisdictions``), within ``radius_miles``
  (default 50), nearest first, each with ``distance_miles``. An unknown place is a 404.
- ``state``: the state's centers, by name, with no distance.

Every row carries its source and the date the source was updated. An empty result says why in ``empty_reason`` and
never invents a row. A relation not published yet answers 200 with ``available: false``.
"""

from __future__ import annotations

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.job_resources import SOURCE_NAME, SOURCE_URL, _address
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/jobs", tags=["jobs"])
tracer = trace.get_tracer(__name__)

DEFAULT_RADIUS_MILES = 50.0
DEFAULT_LIMIT = 10
MAX_LIMIT = 50

# Great-circle distance in miles from the place's centroid (haversine; 3958.8 = Earth's radius in miles).
_DIST = (
    "3958.8 * 2 * asin(sqrt(power(sin(radians(r.latitude - p.lat) / 2), 2) + cos(radians(p.lat)) "
    "* cos(radians(r.latitude)) * power(sin(radians(r.longitude - p.lon) / 2), 2)))"
)
_COLS = (
    "r.resource_id, r.name, r.resource_type, r.address_line1, r.address_line2, r.city, r.state_code, r.zip, "
    "r.phone, r.website_url, r.source_updated_at"
)

# One row per center found, or one row with a null resource_id when the place exists but no center is near;
# no rows at all when the place is unknown. $1 jurisdiction_id, $2 radius in miles, $3 limit.
PLACE_SQL = f"""
WITH p AS (
    SELECT jurisdiction_id, name, state_code, latitude::float8 AS lat, longitude::float8 AS lon
    FROM jurisdictions WHERE jurisdiction_id = $1
)
SELECT p.name AS place_name, p.state_code AS place_state_code, p.lat AS place_lat, n.*
FROM p
LEFT JOIN LATERAL (
    SELECT {_COLS}, {_DIST} AS distance_miles
    FROM job_resource AS r
    WHERE p.lat IS NOT NULL AND p.lon IS NOT NULL
      AND r.latitude IS NOT NULL AND r.longitude IS NOT NULL
      AND r.latitude BETWEEN p.lat - $2::float8 / 69.0 AND p.lat + $2::float8 / 69.0
      AND {_DIST} <= $2::float8
    ORDER BY distance_miles, r.resource_id
    LIMIT $3
) AS n ON true
"""

STATE_SQL = f"""
SELECT {_COLS}, NULL::float8 AS distance_miles, count(*) OVER () AS total
FROM job_resource AS r
WHERE r.state_code = $1
ORDER BY r.name, r.resource_id
LIMIT $2
"""


class JobCenter(BaseModel):
    resource_id: str
    name: str
    resource_type: str
    address: str | None = None
    city: str | None = None
    state_code: str | None = None
    phone: str | None = None
    website_url: str | None = None
    distance_miles: float | None = None
    source: str = SOURCE_NAME
    source_url: str = SOURCE_URL
    source_updated_at: str | None = None


class JobsNearPlace(BaseModel):
    jurisdiction_id: str | None = None
    place_name: str | None = None
    state_code: str | None = None
    radius_miles: float | None = None
    available: bool = False
    total: int = 0
    jobs: list[JobCenter] = []
    # Why the list is empty, in plain words; null when it has rows.
    empty_reason: str | None = None


def to_center(r) -> JobCenter:
    dist = r["distance_miles"]
    updated = r["source_updated_at"]
    return JobCenter(
        resource_id=str(r["resource_id"]),
        name=r["name"] or "American Job Center",
        resource_type=r["resource_type"],
        address=_address(r),
        city=r["city"],
        state_code=r["state_code"],
        phone=r["phone"],
        website_url=r["website_url"],
        distance_miles=round(float(dist), 1) if dist is not None else None,
        source_updated_at=updated.isoformat() if updated else None,
    )


@router.get("", response_model=JobsNearPlace)
async def jobs_near_place(
    jurisdiction_id: str | None = Query(None, description="A place: the job centers nearest its centroid."),
    state: str | None = Query(None, description="2-letter state code: the state's job centers."),
    radius_miles: float = Query(DEFAULT_RADIUS_MILES, gt=0, le=200, description="With jurisdiction_id only."),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
) -> JobsNearPlace:
    """American Job Centers near one place, or in one state, each with its source and date."""
    state_code = _state_code(state)
    if not jurisdiction_id and not state_code:
        raise HTTPException(status_code=400, detail="Give jurisdiction_id or state.")
    with tracer.start_as_current_span("jobs.near") as span:
        span.set_attribute("jobs.jurisdiction_id", jurisdiction_id or "")
        span.set_attribute("jobs.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if jurisdiction_id:
                    rows = await conn.fetch(PLACE_SQL, jurisdiction_id, radius_miles, limit)
                else:
                    rows = await conn.fetch(STATE_SQL, state_code, limit)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("jobs near a place: relation not published yet ({})", e)
            return JobsNearPlace(
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                empty_reason="Job center data isn't published yet.",
            )
        except Exception as exc:
            logger.exception("jobs near a place failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Job centers are unavailable right now.") from exc

        if jurisdiction_id:
            if not rows:
                raise HTTPException(status_code=404, detail=f"No place with jurisdiction_id {jurisdiction_id}.")
            first = rows[0]
            jobs = [to_center(r) for r in rows if r["resource_id"] is not None]
            reason = None
            if not jobs:
                reason = (
                    "We don't have a location for this place, so we can't find centers near it."
                    if first["place_lat"] is None
                    else f"No American Job Center within {radius_miles:g} miles in our data."
                )
            span.set_attribute("jobs.count", len(jobs))
            return JobsNearPlace(
                jurisdiction_id=jurisdiction_id,
                place_name=first["place_name"],
                state_code=first["place_state_code"],
                radius_miles=radius_miles,
                available=True,
                total=len(jobs),
                jobs=jobs,
                empty_reason=reason,
            )

        jobs = [to_center(r) for r in rows]
        span.set_attribute("jobs.count", len(jobs))
        return JobsNearPlace(
            state_code=state_code,
            available=True,
            total=int(rows[0]["total"]) if rows else 0,
            jobs=jobs,
            empty_reason=None if jobs else "No American Job Center in this state in our data.",
        )
