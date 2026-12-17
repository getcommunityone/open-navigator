"""A city's council districts, from the city's own published map (#4218).

- ``GET /api/jurisdictions/{id}/council-districts``: id is the jurisdiction_id ('tuscaloosa_0177256') or the Census
  geoid ('0177256'). 404 for an unknown place. A place whose map we don't hold yet answers ``available: false`` with
  no districts, so the page can say so; it never draws districts we don't have.

The page finds the reader's district in the browser, from a tap on the map or the device's location, so no point is
ever sent here. Each district carries its member and contact details as the city's layer lists them (officials are
public in their role); a vacant seat has no member. Reads ``public.council_district``.
Design: web_docs/docs/development/council-districts.md
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["council-districts"])
tracer = trace.get_tracer(__name__)


class CouncilDistrict(BaseModel):
    council_district_id: str
    district_number: int | None = None
    district_label: str = Field(
        ..., description="Plain words for the district, such as 'District 3'."
    )
    is_vacant: bool = Field(
        False, description="The city's layer lists the seat as vacant."
    )
    member_name: str | None = Field(
        None, description="The council member as the city lists them; null when vacant."
    )
    person_id: str | None = Field(
        None, description="The member's page on our site, when matched to our roster."
    )
    contact_email: str | None = None
    contact_phone: str | None = None
    district_url: str | None = Field(
        None, description="The city's own page for the district."
    )
    polling_place: str | None = Field(
        None, description="Where the district votes in council elections, per the city."
    )
    polling_note: str | None = Field(
        None,
        description="The city's own note on the next council election, as written.",
    )
    label_lat: float = Field(
        ..., description="A point inside the district, where the map puts its number."
    )
    label_lon: float
    geometry: dict[str, Any] = Field(
        ..., description="GeoJSON (WGS84), about 5 m at the edges."
    )


class CouncilDistricts(BaseModel):
    jurisdiction_id: str
    jurisdiction_name: str
    available: bool = Field(
        False, description="False when we hold no council district map for this place."
    )
    districts: list[CouncilDistrict] = []
    source_map_url: str | None = Field(
        None, description="The city's own district map, for people."
    )
    read_at: datetime | None = Field(
        None, description="When we last read the city's map."
    )


_JURISDICTION_SQL = """
    SELECT jurisdiction_id, name
    FROM public.jurisdictions
    WHERE jurisdiction_id = $1 OR geoid = $1
    ORDER BY (jurisdiction_id = $1) DESC, jurisdiction_type
    LIMIT 1
"""

_DISTRICTS_SQL = """
    SELECT council_district_id, district_number, district_label, is_vacant, member_name, person_id, contact_email,
           contact_phone, district_url, polling_place, polling_note, geometry, label_lat, label_lon, source_map_url, read_at
    FROM public.council_district
    WHERE jurisdiction_id = $1
    ORDER BY district_number NULLS LAST, district_label
"""


def _geometry(value: Any) -> dict[str, Any]:
    # asyncpg hands jsonb back as text unless a codec is set on the pool.
    return json.loads(value) if isinstance(value, str) else value


def build_districts(
    jur: dict[str, Any], rows: list[dict[str, Any]]
) -> CouncilDistricts:
    districts = [
        CouncilDistrict(
            **{k: r.get(k) for k in CouncilDistrict.model_fields if k != "geometry"},
            geometry=_geometry(r["geometry"]),
        )
        for r in rows
    ]
    return CouncilDistricts(
        jurisdiction_id=jur["jurisdiction_id"],
        jurisdiction_name=jur["name"],
        available=bool(districts),
        districts=districts,
        source_map_url=rows[0]["source_map_url"] if rows else None,
        read_at=min((r["read_at"] for r in rows), default=None),
    )


@router.get(
    "/jurisdictions/{jurisdiction_id}/council-districts",
    response_model=CouncilDistricts,
)
async def get_council_districts(jurisdiction_id: str) -> CouncilDistricts:
    """The place's council districts with their members, or ``available: false`` when we hold no map."""
    with tracer.start_as_current_span("get_council_districts") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                jur = await conn.fetchrow(_JURISDICTION_SQL, jurisdiction_id)
                if jur is None:
                    raise HTTPException(status_code=404, detail="Unknown jurisdiction")
                try:
                    rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _DISTRICTS_SQL, jur["jurisdiction_id"]
                        )
                    ]
                except asyncpg.exceptions.UndefinedTableError:
                    logger.warning("council_district is not published here yet")
                    rows = []
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - surface as 500 without internals
            logger.error(
                "council districts query failed for {}: {}", jurisdiction_id, exc
            )
            raise HTTPException(
                status_code=500, detail="Failed to load council districts"
            )
        span.set_attribute("district_count", len(rows))
        return build_districts(dict(jur), rows)
