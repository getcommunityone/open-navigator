"""``GET /api/governing-body?address=`` (#244, CORE-4.1): which body governs an address, its city or its county.

A resident who lobbies the wrong body loses weeks. Inside a city's or village's limits the city governs local matters;
on unincorporated land the county does, or, in the states where towns and townships are governments, the town.

The point-in-polygon step is the U.S. Census Geocoder (``geographies/onelineaddress``: public, no key, Census
boundaries), so we hold no boundary files for it. Its layers give GEOIDs that match ``jurisdictions.geoid``:
an incorporated place is 7 digits, a county subdivision 10, a county 5.

The address is used for the lookup only: it is never stored or logged (AGENTS.md, Privacy: our users' data). A place
Census matched but ``jurisdictions`` doesn't hold comes back with the Census name and a null ``jurisdiction_id``,
never a guessed id.
"""

from __future__ import annotations

from typing import Any, Literal

import asyncpg
import httpx
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/governing-body", tags=["jurisdictions"])
tracer = trace.get_tracer(__name__)

CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
CENSUS_SOURCE = "U.S. Census Bureau Geocoder (current boundaries)"
USER_AGENT = "open-navigator (civic data; https://github.com/getcommunityone/open-navigator)"
LAYERS = ("Incorporated Places", "County Subdivisions", "Counties")
#: Census functional status of a government that is active (A) or, for county subdivisions, active with limits (B, C).
ACTIVE_PLACE = {"A"}
ACTIVE_SUBDIVISION = {"A", "B", "C"}

Basis = Literal["incorporated_place", "town_or_township", "county"]


class Body(BaseModel):
    jurisdiction_id: str | None = Field(None, description="Our id, or null when jurisdictions doesn't hold this GEOID.")
    name: str
    jurisdiction_type: str | None = None
    geoid: str
    state_code: str | None = None


class GoverningBody(BaseModel):
    matched_address: str | None = Field(None, description="The address as Census matched it.")
    governing: Body | None = Field(None, description="The body that governs local matters at this address.")
    county: Body | None = Field(None, description="The county the address is in (it governs county matters either way).")
    unincorporated: bool | None = Field(None, description="True outside every incorporated place; null when not matched.")
    basis: Basis | None = None
    source: str = CENSUS_SOURCE


def _first(geos: dict[str, Any], layer: str, active: set[str]) -> dict[str, Any] | None:
    for g in geos.get(layer) or []:
        if isinstance(g, dict) and str(g.get("FUNCSTAT") or "").upper() in active and g.get("GEOID"):
            return g
    return None


def pick_bodies(geos: dict[str, Any]) -> tuple[Basis | None, dict[str, Any] | None, dict[str, Any] | None]:
    """(basis, governing layer row, county layer row) from one Census match's ``geographies``.

    Inside an active incorporated place the place governs. Outside every place, an active county subdivision (a town
    or township government) governs; otherwise the county. A census-designated place is not a government, so it never
    governs (it isn't in the Incorporated Places layer)."""
    county = next((g for g in geos.get("Counties") or [] if isinstance(g, dict) and g.get("GEOID")), None)
    place = _first(geos, "Incorporated Places", ACTIVE_PLACE)
    if place:
        return "incorporated_place", place, county
    town = _first(geos, "County Subdivisions", ACTIVE_SUBDIVISION)
    if town:
        return "town_or_township", town, county
    if county:
        return "county", county, county
    return None, None, None


async def census_match(address: str) -> dict[str, Any] | None:
    """The first Census address match (``addressMatches[0]``), or None. One request, identified, with a timeout."""
    params = {
        "address": address,
        "benchmark": "Public_AR_Current",
        "vintage": "Current_Current",
        "layers": ",".join(LAYERS),
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(CENSUS_URL, params=params)
        resp.raise_for_status()
        matches = ((resp.json() or {}).get("result") or {}).get("addressMatches") or []
    return matches[0] if matches else None


_SQL = "SELECT jurisdiction_id, name, jurisdiction_type, geoid, state_code FROM jurisdictions WHERE geoid = ANY($1::text[])"


async def lookup(geoids: list[str]) -> dict[str, dict[str, Any]]:
    """Our jurisdictions by GEOID; an empty map when the table can't be read (the Census names are still served)."""
    if not geoids:
        return {}
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(_SQL, geoids)
    except (asyncpg.PostgresError, OSError, RuntimeError) as e:  # the answer still stands on Census alone
        logger.warning("governing body: jurisdictions lookup failed ({})", type(e).__name__)
        return {}
    return {str(r["geoid"]): dict(r) for r in rows}


def to_body(row: dict[str, Any] | None, ours: dict[str, dict[str, Any]]) -> Body | None:
    if not row:
        return None
    geoid = str(row["GEOID"])
    j = ours.get(geoid)
    return Body(
        jurisdiction_id=j["jurisdiction_id"] if j else None,
        name=(j or {}).get("name") or row.get("NAME") or row.get("BASENAME") or geoid,
        jurisdiction_type=(j or {}).get("jurisdiction_type"),
        geoid=geoid,
        state_code=(j or {}).get("state_code"),
    )


@router.get("", response_model=GoverningBody)
async def governing_body(
    address: str = Query(..., min_length=5, max_length=200, description="A one-line US street address."),
) -> GoverningBody:
    """Whether the city, the town or the county governs this address, by Census boundaries."""
    with tracer.start_as_current_span("governing-body.lookup") as span:
        try:
            match = await census_match(address.strip())
        except (httpx.HTTPError, ValueError) as exc:
            # never log the address itself
            logger.warning("governing body: Census geocoder unavailable ({})", type(exc).__name__)
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="The address lookup is unavailable right now.") from exc
        if not match:
            span.set_attribute("governing_body.matched", False)
            return GoverningBody()
        basis, gov, county = pick_bodies(match.get("geographies") or {})
        ours = await lookup([str(r["GEOID"]) for r in (gov, county) if r])
        span.set_attribute("governing_body.matched", True)
        span.set_attribute("governing_body.basis", basis or "")
        return GoverningBody(
            matched_address=match.get("matchedAddress"),
            governing=to_body(gov, ours),
            county=to_body(county, ours),
            unincorporated=None if basis is None else basis != "incorporated_place",
            basis=basis,
        )
