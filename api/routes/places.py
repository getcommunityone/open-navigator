"""
``GET /api/places/lookup``: which government a page is about (#4204).

The Your town pages live at ``/jurisdiction/:id`` and the header keeps a saved place as a state and a city name. Both
are turned into one row of ``public.jurisdictions`` here: its id, name, kind, state and county.
"""

from __future__ import annotations

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import (
    COUNTY_OF_SQL,
    PLACE_BY_NAME_SQL,
    clean_place_id,
    place_by_id,
    shares_city_name,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)


class PlaceIdentity(BaseModel):
    jurisdiction_id: str
    name: str = Field(..., description="The government's name, e.g. 'Tuscaloosa' or 'Tuscaloosa County'.")
    jurisdiction_type: str = Field(..., description="city, town, county, school_district or state.")
    state_code: str | None = None
    state: str | None = None
    county_name: str | None = Field(
        None, description="The county a city or town is in; null when it lies in more than one or isn't known."
    )
    county_geoid: str | None = Field(None, description="That county's 5-digit geoid; its own page is /jurisdiction/{county_geoid}.")
    geoid: str | None = None
    shares_city_name: bool = Field(
        False,
        description="A town with a city of the same name in its state: records kept by name alone (officials, tax rates) "
        "are the city's, so the town's page leaves them out.",
    )
    nickname: str | None = Field(
        None,
        description="The place's approved Wikidata nickname, shown as 'Around [nickname]' (#4212); null when none is approved.",
    )
    nickname_source_url: str | None = Field(None, description="The Wikidata item the nickname comes from.")


NICKNAME_SQL = "SELECT nickname, source_url FROM place_nickname WHERE jurisdiction_id = $1::text"


async def approved_nickname(conn, jurisdiction_id: str) -> tuple[str | None, str | None]:
    """The place's approved nickname and its source, or (None, None): also when the table isn't here yet."""
    try:
        row = await conn.fetchrow(NICKNAME_SQL, jurisdiction_id)
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("places.lookup: place_nickname isn't here yet ({})", e)
        return None, None
    return (row.get("nickname"), row.get("source_url")) if row else (None, None)


@router.get("/lookup", response_model=PlaceIdentity)
async def lookup_place(
    jurisdiction_id: str | None = Query(None, description="A jurisdiction_id, or a census geoid."),
    state: str | None = Query(None, description="2-letter state code, with city."),
    city: str | None = Query(None, description="Place name within the state (the header's saved place)."),
) -> PlaceIdentity:
    """
    One place's identity, by id or by state and city.

    Example:
        GET /api/places/lookup?jurisdiction_id=tuscaloosa_0177256
        GET /api/places/lookup?state=AL&city=Tuscaloosa
    """
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    st = (state or "").strip().upper()
    name = (city or "").strip()
    if not jid and not (len(st) == 2 and name):
        raise HTTPException(status_code=422, detail="Give jurisdiction_id, or state and city")
    with tracer.start_as_current_span("places.lookup") as span:
        span.set_attribute("places.jurisdiction_id", jid or "")
        span.set_attribute("places.state", st)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await place_by_id(conn, jid) if jid else await conn.fetchrow(PLACE_BY_NAME_SQL, st, name)
                if row is None:
                    raise HTTPException(status_code=404, detail="No place matches")
                out = PlaceIdentity(**dict(row), shares_city_name=await shares_city_name(conn, row))
                out.nickname, out.nickname_source_url = await approved_nickname(conn, out.jurisdiction_id)
                if out.jurisdiction_type == "county":
                    out.county_name, out.county_geoid = out.name, out.geoid
                elif out.jurisdiction_type in ("city", "town") and out.geoid:
                    try:
                        counties = await conn.fetch(COUNTY_OF_SQL, out.geoid)
                    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
                        logger.warning("places.lookup: county crosswalk isn't here yet ({})", e)
                        counties = []
                    one = counties[0] if len(counties) == 1 else None
                    out.county_name = one["county_name"] if one else None
                    out.county_geoid = one["county_fips"] if one else None
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("places.lookup failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to look up the place") from None
    return out
