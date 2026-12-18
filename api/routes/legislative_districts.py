"""``POST /api/governing-body/districts`` (#4404): the state senate, state house and U.S. House district for a point.

Council districts come city by city (#4218), so most places have none yet. State and congressional districts are
national, so every reader can find theirs. The Census Geocoder (the same call as ``POST /api/governing-body``) names the
districts that hold the point; their GEOIDs are ``public.legislative_district``'s, which carries the Census label, and
``public.legislative_district_member`` names who holds each state seat today (Open States). A seat we can't match is
left empty, never guessed, and Congress members aren't held yet.

The point arrives in the body, the same way as ``POST /api/governing-body``: it is used for this one answer and never
stored, logged, put on a span or cached (AGENTS.md, Privacy: our users' data; #4312, #4340). An address is refused.
It shares that route's path, so it shares its rate limit and is never response-cached.
Design: web_docs/docs/development/legislative-districts.md
"""

from __future__ import annotations

from typing import Any, Literal

import asyncpg
import httpx
from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes import governing_body as gb
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/governing-body", tags=["jurisdictions"])
tracer = trace.get_tracer(__name__)

Layer = Literal["sldu", "sldl", "cd"]

#: Census names its layers with the year or Congress ("2026 State Legislative Districts - Upper",
#: "120th Congressional Districts"), so a layer is found by the words that don't change.
CENSUS_LAYER_WORDS: dict[Layer, str] = {
    "sldu": "state legislative districts - upper",
    "sldl": "state legislative districts - lower",
    "cd": "congressional districts",
}
CENSUS_LAYERS = ("all",)


class DistrictMember(BaseModel):
    name: str
    person_id: str | None = Field(
        None, description="Their page on our site, when we have one."
    )
    role_title: str | None = Field(
        None, description="Such as 'Senator' or 'Representative'."
    )


class District(BaseModel):
    layer: Layer
    geoid: str
    legislative_district_id: str | None = Field(
        None, description="Our id, or null when we don't hold this district."
    )
    district_label: str = Field(
        ..., description="The Census's words, such as 'State Senate District 21'."
    )
    members: list[DistrictMember] = Field(
        default_factory=list,
        description="Who holds the seat today, where we hold them; empty means we don't know.",
    )


class LegislativeDistricts(BaseModel):
    state_senate: District | None = None
    state_house: District | None = None
    us_house: District | None = None
    source: str = gb.CENSUS_SOURCE


def pick_districts(geos: dict[str, Any]) -> dict[Layer, dict[str, Any]]:
    """The first Census row of each district layer, by the layer's lasting words."""
    picked: dict[Layer, dict[str, Any]] = {}
    for key, rows in geos.items():
        name = str(key).lower()
        for layer, words in CENSUS_LAYER_WORDS.items():
            if words in name and layer not in picked and rows:
                picked[layer] = rows[0]
    return picked


_DISTRICT_SQL = """
    SELECT legislative_district_id, layer, geoid, district_label
    FROM legislative_district
    WHERE legislative_district_id = ANY($1::text[])
"""

_MEMBER_SQL = """
    SELECT legislative_district_id, member_name, person_id, role_title
    FROM legislative_district_member
    WHERE legislative_district_id = ANY($1::text[])
    ORDER BY legislative_district_id, member_name
"""


async def lookup(
    ids: list[str],
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Our districts and their members by id; empty when the tables can't be read (the Census labels still stand)."""
    if not ids:
        return {}, {}
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            districts = {
                r["legislative_district_id"]: dict(r)
                for r in await conn.fetch(_DISTRICT_SQL, ids)
            }
            members: dict[str, list[dict[str, Any]]] = {}
            for r in await conn.fetch(_MEMBER_SQL, ids):
                members.setdefault(r["legislative_district_id"], []).append(dict(r))
    except (asyncpg.PostgresError, OSError, RuntimeError) as e:
        logger.warning("legislative districts: lookup failed ({})", type(e).__name__)
        return {}, {}
    return districts, members


def to_district(
    layer: Layer,
    row: dict[str, Any] | None,
    ours: dict[str, dict[str, Any]],
    members: dict[str, list[dict[str, Any]]],
) -> District | None:
    if not row or not row.get("GEOID"):
        return None
    geoid = str(row["GEOID"])
    key = f"{layer}:{geoid}"
    mine = ours.get(key)
    return District(
        layer=layer,
        geoid=geoid,
        legislative_district_id=key if mine else None,
        district_label=(mine or {}).get("district_label")
        or row.get("NAME")
        or row.get("BASENAME")
        or geoid,
        members=[
            DistrictMember(
                name=m["member_name"],
                person_id=m.get("person_id"),
                role_title=m.get("role_title"),
            )
            for m in members.get(key, [])
            if m.get("member_name")
        ],
    )


@router.post("/districts", response_model=LegislativeDistricts)
async def legislative_districts(
    body: gb.LookupRequest, response: Response
) -> LegislativeDistricts:
    """The state senate, state house and U.S. House district for a point. Nothing the reader sends is kept."""
    response.headers["Cache-Control"] = "no-store"
    with tracer.start_as_current_span("legislative-districts.lookup") as span:
        try:
            geos = await gb.census_point(body.latitude, body.longitude, CENSUS_LAYERS)
        except (httpx.HTTPError, ValueError, AttributeError, TypeError) as exc:
            # A web error's text holds the request's URL, and so the point: log and send only its type.
            logger.warning(
                "legislative districts: Census geocoder unavailable ({})",
                type(exc).__name__,
            )
            raise HTTPException(
                status_code=503, detail="The lookup is unavailable right now."
            ) from None
        picked = pick_districts(geos or {})
        span.set_attribute("legislative_districts.found", len(picked))
        if not picked:
            return LegislativeDistricts()
        ours, members = await lookup(
            [
                f"{layer}:{row['GEOID']}"
                for layer, row in picked.items()
                if row.get("GEOID")
            ]
        )
        return LegislativeDistricts(
            state_senate=to_district("sldu", picked.get("sldu"), ours, members),
            state_house=to_district("sldl", picked.get("sldl"), ours, members),
            us_house=to_district("cd", picked.get("cd"), ours, members),
        )
