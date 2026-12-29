"""GET /api/health-care-access (#2549): county health care supply index.

Reads ``public.county_health_care_access`` (one row per U.S. county): counts and rates per 100,000
residents of hospitals (HIFLD), health centers (HRSA), dentists (CMS NPPES, taxonomy ``1223*``),
mental health facilities, and addiction treatment facilities (SAMHSA FindTreatment.gov), plus
``health_care_access_index`` (0–100 mean percentile rank across available measures).

A missing source stays ``null`` — never coerced to ``0``. While the mart isn't published yet, the
route answers ``{available: false, state_code: ..., counties: []}``.
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/health-care-access", tags=["health-care-access"])
tracer = trace.get_tracer(__name__)

_STATE_RE = re.compile(r"^[A-Z]{2}$")

_COLUMNS = """
    county_fips,
    county_jurisdiction_id,
    state_code,
    state,
    county_name,
    population,
    hospitals,
    health_centers,
    dentists,
    mental_health_facilities,
    addiction_facilities,
    hospitals_per_100k,
    health_centers_per_100k,
    dentists_per_100k,
    mental_health_facilities_per_100k,
    addiction_facilities_per_100k,
    measures_available,
    health_care_access_index,
    sources_as_of
"""

_BY_STATE_SQL = f"""
    SELECT {_COLUMNS}
    FROM county_health_care_access
    WHERE state_code = $1
    ORDER BY county_name, county_fips
"""

_ALL_SQL = f"""
    SELECT {_COLUMNS}
    FROM county_health_care_access
    ORDER BY state_code, county_name, county_fips
"""


class CountyHealthCareAccess(BaseModel):
    county_fips: str
    county_jurisdiction_id: str | None = None
    state_code: str
    state: str | None = None
    county_name: str
    population: int | None = None
    hospitals: int | None = None
    health_centers: int | None = None
    dentists: int | None = None
    mental_health_facilities: int | None = None
    addiction_facilities: int | None = None
    hospitals_per_100k: float | None = None
    health_centers_per_100k: float | None = None
    dentists_per_100k: float | None = None
    mental_health_facilities_per_100k: float | None = None
    addiction_facilities_per_100k: float | None = None
    measures_available: int = 0
    health_care_access_index: float | None = None
    sources_as_of: str | None = None


class HealthCareAccessResponse(BaseModel):
    available: bool = True
    state_code: str | None = None
    counties: list[CountyHealthCareAccess] = Field(default_factory=list)


def _num(val: Any) -> float | None:
    return float(val) if val is not None else None


def _row_to_model(row: Any) -> CountyHealthCareAccess:
    r = dict(row)
    as_of = r.get("sources_as_of")
    return CountyHealthCareAccess(
        county_fips=str(r["county_fips"]),
        county_jurisdiction_id=r.get("county_jurisdiction_id"),
        state_code=str(r["state_code"]),
        state=r.get("state"),
        county_name=str(r["county_name"]),
        population=int(r["population"]) if r.get("population") is not None else None,
        hospitals=int(r["hospitals"]) if r.get("hospitals") is not None else None,
        health_centers=int(r["health_centers"]) if r.get("health_centers") is not None else None,
        dentists=int(r["dentists"]) if r.get("dentists") is not None else None,
        mental_health_facilities=(
            int(r["mental_health_facilities"])
            if r.get("mental_health_facilities") is not None
            else None
        ),
        addiction_facilities=(
            int(r["addiction_facilities"])
            if r.get("addiction_facilities") is not None
            else None
        ),
        hospitals_per_100k=_num(r.get("hospitals_per_100k")),
        health_centers_per_100k=_num(r.get("health_centers_per_100k")),
        dentists_per_100k=_num(r.get("dentists_per_100k")),
        mental_health_facilities_per_100k=_num(r.get("mental_health_facilities_per_100k")),
        addiction_facilities_per_100k=_num(r.get("addiction_facilities_per_100k")),
        measures_available=int(r["measures_available"]) if r.get("measures_available") is not None else 0,
        health_care_access_index=_num(r.get("health_care_access_index")),
        sources_as_of=as_of.isoformat() if hasattr(as_of, "isoformat") else (str(as_of) if as_of is not None else None),
    )


@router.get("", response_model=HealthCareAccessResponse)
async def get_health_care_access(
    state: str | None = Query(None, description="Two-letter state code (e.g. AL). Omit for all counties."),
) -> HealthCareAccessResponse:
    state_code: str | None = None
    if state is not None and state.strip():
        state_code = state.strip().upper()
        if not _STATE_RE.match(state_code):
            raise HTTPException(status_code=422, detail="state must be a two-letter code (e.g. AL).")

    with tracer.start_as_current_span("health-care-access") as span:
        if state_code:
            span.set_attribute("health_care_access.state_code", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if state_code:
                    rows = await conn.fetch(_BY_STATE_SQL, state_code)
                else:
                    rows = await conn.fetch(_ALL_SQL)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as exc:
            logger.warning("health-care-access: table not published yet ({})", exc)
            return HealthCareAccessResponse(available=False, state_code=state_code, counties=[])
        except Exception as exc:
            logger.error("health-care-access failed: {}", exc)
            raise HTTPException(
                status_code=503, detail="Health care access data is unavailable right now."
            ) from exc

        counties = [_row_to_model(row) for row in rows]
        span.set_attribute("health_care_access.count", len(counties))
        return HealthCareAccessResponse(available=True, state_code=state_code, counties=counties)
