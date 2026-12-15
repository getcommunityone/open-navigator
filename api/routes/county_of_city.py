"""
The county a city or town is in (#1181), so Search can offer "Include all of <County>" for any city.

``GET /api/jurisdictions/county-of?state=AL&city=Tuscaloosa``
    ``{state_code, city, county_name, county_fips, matched}`` from ``public.jurisdiction_county_crosswalk`` (one row per
    city or town geoid, with its containing county's 5-digit FIPS, built from the Census spatial enrichment). The city
    name is matched case-insensitively within the state. ``matched`` is:

    - ``one``: one county; ``county_fips`` (and ``county_name`` when the county row has one) are set;
    - ``none``: no city or town of that name in the state;
    - ``ambiguous``: the name is a city or town in more than one county of the state, so no county is guessed.

The ``county_fips`` is what Search's existing ``county_fips`` filter takes (``resolve_county_crosswalk``,
``api/routes/search_postgres.py``). A relation not published yet answers 200 with ``matched: unavailable``.
"""

from __future__ import annotations

import re
from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/jurisdictions", tags=["jurisdictions"])
tracer = trace.get_tracer(__name__)

_CITY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .'()-]{0,79}$")
_SQL = """
    SELECT DISTINCT county_fips, county_name
    FROM jurisdiction_county_crosswalk
    WHERE state_code = $1 AND lower(name) = lower($2) AND county_fips IS NOT NULL
    ORDER BY county_fips
    LIMIT 5
"""


class CountyOfCity(BaseModel):
    state_code: str
    city: str
    county_name: str | None = None
    county_fips: str | None = None
    matched: Literal["one", "none", "ambiguous", "unavailable"] = "none"


@router.get("/county-of", response_model=CountyOfCity)
async def county_of_city(
    state: str = Query(..., description="2-letter state code."),
    city: str = Query(
        ..., description="City or town name, as the scope label shows it."
    ),
) -> CountyOfCity:
    state_code = _state_code(state)
    name = " ".join((city or "").split())
    if not state_code or not _CITY_RE.match(name):
        raise HTTPException(
            status_code=400, detail="Give a 2-letter state and a city name."
        )
    out = CountyOfCity(state_code=state_code, city=name)
    with tracer.start_as_current_span("jurisdictions.county-of") as span:
        span.set_attribute("jurisdictions.state", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, state_code, name)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            logger.warning("county-of: crosswalk not published yet ({})", e)
            out.matched = "unavailable"
            return out
        except Exception as exc:
            logger.exception("county-of failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="County lookup is unavailable right now."
            ) from exc
    fips = {r["county_fips"] for r in rows}
    if len(fips) == 1:
        out.matched = "one"
        out.county_fips = rows[0]["county_fips"]
        out.county_name = next(
            (r["county_name"] for r in rows if r["county_name"]), None
        )
    elif len(fips) > 1:
        out.matched = "ambiguous"
    return out
