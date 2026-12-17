"""``POST /api/governing-body`` (#244, CORE-4.1): which body governs an address or a point, its city or its county.

A resident who lobbies the wrong body loses weeks. Inside a city's or village's limits the city governs local matters;
on unincorporated land the county does, or, in the states where towns and townships are governments, the town.

The point-in-polygon step is the U.S. Census Geocoder (``geographies/onelineaddress``: public, no key, Census
boundaries), so we hold no boundary files for it. Its layers give GEOIDs that match ``jurisdictions.geoid``:
an incorporated place is 7 digits, a county subdivision 10, a county 5.

The reader's address, or the point their device gave, arrives in the body, so it is in no link, log or browser history
(#4312). It is used for this one answer: never stored, logged, put on a span or cached (AGENTS.md, Privacy: our users'
data). There is no GET form, because a link would carry the address. A place
Census matched but ``jurisdictions`` doesn't hold comes back with the Census name and a null ``jurisdiction_id``,
never a guessed id.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

import asyncpg
import httpx
from core_lib.jurisdictions.state_fips import state_code_for_geoid
from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, model_validator

from api.routes.official_contacts import _COUNTY_SQL as COUNTY_OFFICIALS_SQL
from api.routes.official_contacts import _SQL as PLACE_OFFICIALS_SQL
from api.routes.official_contacts import (
    MAX_OFFICIALS,
    OfficialContact,
    _county_key,
    shape,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/governing-body", tags=["jurisdictions"])
tracer = trace.get_tracer(__name__)

# httpx writes each request's whole URL at INFO, and the Census URL holds the reader's address (#4216).
logging.getLogger("httpx").setLevel(logging.WARNING)

CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
CENSUS_POINT_URL = "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"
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


class LookupRequest(BaseModel):
    """A street address, or a point from the reader's device. One or the other."""

    address: str | None = Field(None, min_length=5, max_length=200, description="A one-line US street address.")
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def _one_question(self) -> LookupRequest:
        if self.address is not None and len(self.address.strip()) < 5:
            raise ValueError("Send a whole street address.")
        point = self.latitude is not None and self.longitude is not None
        half = (self.latitude is None) != (self.longitude is None)
        if half or point == (self.address is not None):
            raise ValueError("Send an address, or a latitude and longitude.")
        return self


class GoverningBody(BaseModel):
    matched_address: str | None = Field(None, description="The address as Census matched it; null for a point.")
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


async def census_match(address: str, layers: tuple[str, ...] = LAYERS) -> dict[str, Any] | None:
    """The first Census address match (``addressMatches[0]``), or None. One request, identified, with a timeout."""
    matches = (await _census(CENSUS_URL, {"address": address}, layers)).get("addressMatches") or []
    return matches[0] if matches else None


async def census_point(latitude: float, longitude: float) -> dict[str, Any] | None:
    """The Census areas a point is in, shaped like an address match, or None outside them all."""
    geos = (await _census(CENSUS_POINT_URL, {"x": longitude, "y": latitude}, LAYERS)).get("geographies") or {}
    return {"geographies": geos} if any(geos.values()) else None


async def _census(url: str, where: dict[str, Any], layers: tuple[str, ...]) -> dict[str, Any]:
    params = {
        **where,
        "benchmark": "Public_AR_Current",
        "vintage": "Current_Current",
        "layers": ",".join(layers),
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return (resp.json() or {}).get("result") or {}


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


@router.post("", response_model=GoverningBody)
async def governing_body(body: LookupRequest, response: Response) -> GoverningBody:
    """Whether the city, the town or the county governs here, by Census boundaries. Nothing the reader sends is kept."""
    response.headers["Cache-Control"] = "no-store"
    return await _resolve(body)


async def _resolve(body: LookupRequest) -> GoverningBody:
    with tracer.start_as_current_span("governing-body.lookup") as span:
        try:
            if body.address is not None:
                match = await census_match(body.address.strip())
            else:
                match = await census_point(body.latitude, body.longitude)
        except (httpx.HTTPError, ValueError, AttributeError, TypeError) as exc:
            # A web error's text holds the request's URL, and so the address: log and send only its type.
            logger.warning("governing body: Census geocoder unavailable ({})", type(exc).__name__)
            raise HTTPException(status_code=503, detail="The address lookup is unavailable right now.") from None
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


# ---------------------------------------------------------------------------------------------------------------- #245
# Census names end in the kind of place ("Testville city", "Oak town"); contact_official names the government
# ("Testville Government", "City of Testville"). These words are dropped from the end before matching.
_PLACE_KIND_WORDS = {"city", "town", "village", "borough", "township", "municipality", "plantation", "charter"}


def place_key(name: str) -> str:
    """``"Tuscaloosa city"`` → ``"Tuscaloosa"``; ``"Oak Bluffs town"`` → ``"Oak Bluffs"`` (split on spaces, no regex on
    outside input)."""
    words = name.split()
    while len(words) > 1 and words[-1].lower() in _PLACE_KIND_WORDS:
        words = words[:-1]
    return " ".join(words)


class GoverningOfficials(BaseModel):
    """The officials of the body that governs an address, and how to contact them (#245, CORE-4.2)."""

    matched_address: str | None = None
    governing: Body | None = None
    basis: Basis | None = None
    #: False when the officials table isn't published, or the body's state couldn't be told.
    available: bool = True
    officials: list[OfficialContact] = []
    #: Plain words on what the list covers and leaves out.
    note: str | None = None
    source: str = CENSUS_SOURCE


NOTE_ALL_SEATS = (
    "All seated officials of this body with an official phone or email on record. Which council district your address "
    "is in isn't looked up yet, so each official's district is shown as the record gives it."
)


class OfficialsRequest(LookupRequest):
    limit: int = Field(10, ge=1, le=MAX_OFFICIALS)


@router.post("/officials", response_model=GoverningOfficials)
async def governing_body_officials(body: OfficialsRequest, response: Response) -> GoverningOfficials:
    """The seated officials of the body that governs here, with their district and official contacts."""
    response.headers["Cache-Control"] = "no-store"
    resolved = await _resolve(body)
    gov = resolved.governing
    if gov is None or resolved.basis is None:
        return GoverningOfficials(matched_address=resolved.matched_address)
    state_code = gov.state_code or state_code_for_geoid(gov.geoid)
    base = {"matched_address": resolved.matched_address, "governing": gov, "basis": resolved.basis}
    if not state_code:
        return GoverningOfficials(**base, available=False, note="The body's state could not be told from the record.")
    if resolved.basis == "county":
        sql, key = COUNTY_OFFICIALS_SQL, _county_key(gov.name)
    else:
        sql, key = PLACE_OFFICIALS_SQL, place_key(gov.name)
    with tracer.start_as_current_span("governing-body.officials") as span:
        span.set_attribute("governing_body.basis", resolved.basis)
        span.set_attribute("governing_body.state", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = list(await conn.fetch(sql, state_code, key, body.limit))
        except asyncpg.exceptions.UndefinedTableError:
            logger.warning("contact_official is not published yet")
            return GoverningOfficials(**base, available=False, note="The officials list isn't published yet.")
        officials = shape(rows)
        span.set_attribute("governing_body.officials", len(officials))
    note = NOTE_ALL_SEATS if officials else "We hold no officials with an official phone or email for this body yet."
    return GoverningOfficials(**base, officials=officials, note=note)
