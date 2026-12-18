"""
A town's public safety stations (#4225): ``GET /api/places/{jurisdiction_id}/public-safety``.

The fire and EMS stations and police stations the U.S. Geological Survey lists in its National Structures Dataset
(``public.public_safety_station``, #4220), for the Public Safety tab of the Your town pages. A city or town lists the
stations placed inside it; a county lists every station in the county. Buildings only: no person, call or incident is in
this source, so nothing here can tie a private person to an arrest, a victim or a health condition (AGENTS.md, "Privacy
and data ethics"). ``summary=true`` gives only the count, for a page deciding whether to show the tab.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id, place_by_id
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)

_MISSING = (
    asyncpg.exceptions.UndefinedTableError,
    asyncpg.exceptions.UndefinedColumnError,
)

ATTRIBUTION = "U.S. Geological Survey, The National Map, National Structures Dataset (public domain)"
SOURCE_URL = "https://www.usgs.gov/programs/national-geospatial-program/national-map"

# The column of public_safety_station that holds a place of each kind.
_SCOPE = {
    "city": "jurisdiction_id",
    "town": "jurisdiction_id",
    "county": "county_jurisdiction_id",
}
# Fire and EMS first, as the site map lists them.
KINDS = ("fire_ems", "police")


class SafetyStation(BaseModel):
    station_id: str = Field(..., description="public_safety_station_id.")
    kind: str = Field(
        ...,
        description="fire_ems (USGS lists fire and EMS stations under one code) or police.",
    )
    name: str
    address: str | None = None
    city: str | None = None
    zip: str | None = None
    lat: float | None = None
    lon: float | None = None


class PlacePublicSafety(BaseModel):
    total: int = Field(0, description="Stations here, of every kind.")
    fire_ems: int = Field(0, description="Fire and EMS stations here.")
    police: int = Field(0, description="Police stations here.")
    stations: list[SafetyStation] = []
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL


async def _place(conn: Any, jurisdiction_id: str) -> Any:
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    row = await place_by_id(conn, jid)
    if row is None:
        raise HTTPException(status_code=404, detail="No place matches")
    return row


def build(rows: list[Any]) -> PlacePublicSafety:
    """The response from the station rows, kinds in site-map order, then by name."""
    out = PlacePublicSafety()
    order = {k: i for i, k in enumerate(KINDS)}
    for r in sorted(
        rows, key=lambda r: (order.get(r["station_kind"], 9), (r["name"] or "").lower())
    ):
        kind = r["station_kind"]
        if kind not in KINDS:
            continue
        lat, lon = r["latitude"], r["longitude"]
        out.stations.append(
            SafetyStation(
                station_id=r["public_safety_station_id"],
                kind=kind,
                name=r["name"],
                address=r["address"],
                city=r["city"],
                zip=r["zip"],
                lat=round(float(lat), 5) if lat is not None else None,
                lon=round(float(lon), 5) if lon is not None else None,
            )
        )
        setattr(out, kind, getattr(out, kind) + 1)
    out.total = out.fire_ems + out.police
    return out


@router.get("/{jurisdiction_id}/public-safety", response_model=PlacePublicSafety)
async def place_public_safety(
    jurisdiction_id: str = Path(
        ..., description="A jurisdiction_id, or a census geoid."
    ),
    summary: bool = Query(
        False,
        description="Only the counts, for a page deciding whether to show a Public Safety tab.",
    ),
) -> PlacePublicSafety:
    """
    The fire and EMS stations and police stations in a city, town or county, from the USGS National Structures Dataset.

    Example:
        GET /api/places/tuscaloosa_0177256/public-safety
    """
    with tracer.start_as_current_span("places.public_safety") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await _place(conn, jurisdiction_id)
                span.set_attribute("places.jurisdiction_id", place["jurisdiction_id"])
                column = _SCOPE.get(place["jurisdiction_type"])
                if column is None:
                    return PlacePublicSafety()
                try:
                    if summary:
                        rows = await conn.fetch(
                            f"SELECT station_kind, count(*) AS n FROM public_safety_station WHERE {column} = $1 "
                            "GROUP BY station_kind",
                            place["jurisdiction_id"],
                        )
                        n = {r["station_kind"]: int(r["n"]) for r in rows}
                        fire, police = n.get("fire_ems", 0), n.get("police", 0)
                        return PlacePublicSafety(
                            total=fire + police, fire_ems=fire, police=police
                        )
                    rows = await conn.fetch(
                        "SELECT public_safety_station_id, station_kind, name, address, city, zip, latitude, longitude "
                        f"FROM public_safety_station WHERE {column} = $1",
                        place["jurisdiction_id"],
                    )
                except _MISSING as e:
                    logger.warning(
                        "places.public_safety: public_safety_station isn't published here yet ({})",
                        e,
                    )
                    return PlacePublicSafety()
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("places.public_safety failed: {}", e)
            raise HTTPException(
                status_code=500, detail="Failed to load public safety stations"
            ) from None
        out = build(list(rows))
        span.set_attribute("places.stations", out.total)
        return out
