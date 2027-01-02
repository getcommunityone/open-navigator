"""``POST /api/near-home`` (#4216, MAP-5.1): what our records hold within 1, 10 or 25 miles of a home.

The reader's 5-digit ZIP code, or the point their device gave, arrives in the body, so it is in no URL, log or browser
history. This answer takes no street address: a body that holds one is refused. The U.S. Census Geocoder
names the block group and the government a point is in. The point is used for this one answer: never stored, logged, put
on a span or cached (AGENTS.md, "Our users' data").

Only a record with a real point of its own is measured, with one exception: a decision about a private home. We never say
where that home is, so it stands at a point inside its Census area (#5560). It is listed when that point is within the
distance asked, marked ``location_is_approximate``, and with no distance, because the home itself can be nearer or farther. A data
center site placed at its town, a decision about a whole road or a whole town, and a meeting (which has no point at all) are
left out, and ``left_out`` says so. A shelter that
keeps its location private is never returned. A ZIP code is an area with no point, so a ZIP answer lists what has that
ZIP in its address and gives no distance.

``POST /api/near-home/areas`` (#6098) names the Census areas people live in inside a ZIP code, for the map a reader picks their
block on: each tract by its part of town and main roads, and each block of 10 or more homes by its streets. The ZIP is in the
body there too.

``POST /api/near-home/find`` (#6107; owner, 2027-01-02, which changes #4340 for this page) finds the reader's block from an address or
the nearest intersection, and names it by its streets. The text goes once to the Census Geocoder and is not kept: it is never
logged, cached or put on a span. The answer also says where the address is, so that its own reader sees their home on the map and how
far each place is from it (owner, 2027-01-02). It goes back to that reader alone.
"""

from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Sequence
from typing import Annotated, Any, Literal

import asyncpg
import httpx
from core_lib.privacy import is_school_board
from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from api import block_finder
from api.home_places import fetch_places
from api.privacy_redaction import ensure_officials, redact_headline
from api.routes.geocode import address_label, census_address
from api.routes.governing_body import (
    LAYERS,
    Body,
    census_point,
    lookup,
    pick_bodies,
    to_body,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/near-home", tags=["near-home"])
tracer = trace.get_tracer(__name__)

BLOCK_GROUPS = "Census Block Groups"
# The layer is named for its census: blocks and tracts are redrawn every ten years.
BLOCKS = "2020 Census Blocks"
RADIUS_MILES = 1.0
#: How many of each kind are listed: decisions newest first, places nearest first. ``counts`` holds how many there are.
PER_KIND = 5
MILES_PER_DEGREE = 69.0
_HTTP_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
_DOMAIN_RE = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?$", re.IGNORECASE)
_ZIP_SQL = "SELECT 1 FROM zip_centroid WHERE zip = $1"

_AREAS_SQL = (
    "SELECT area_geoid, area_kind, tract_geoid, area_name, latitude, longitude FROM zip_census_area WHERE zip = $1 "
    "ORDER BY area_name, area_geoid"
)
#: The block's own name when it has one, else its tract's.
_AREA_NAME_SQL = (
    "SELECT area_name FROM zip_census_area WHERE area_geoid = ANY($1::text[]) ORDER BY length(area_geoid) DESC, zip LIMIT 1"
)

Kind = Literal["decision", "data_center", "health", "food", "shelter", "jobs"]
Scope = Literal["mile", "zip", "neighborhood"]


class NearHomeRequest(BaseModel):
    """A ZIP code, or a point from the reader's device. One or the other, and nothing else."""

    model_config = ConfigDict(extra="forbid")

    zip: str | None = Field(None, pattern=r"^[0-9]{5}$", description="A 5-digit ZIP code.")
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    radius_miles: Literal[1, 10, 25] = Field(1, description="How far from the point to look. A ZIP answer has no distance.")

    @model_validator(mode="after")
    def _one_question(self) -> NearHomeRequest:
        given = (self.latitude is not None, self.longitude is not None)
        if given not in ((True, True), (False, False)) or given[0] == (self.zip is not None):
            raise ValueError("Send a ZIP code, or a latitude and longitude.")
        return self


class NearItem(BaseModel):
    kind: Kind
    id: str
    name: str
    detail: str | None = Field(None, description="The listing's own street address, or a decision's government and outcome.")
    phone: str | None = None
    day: str | None = Field(None, description="A decision's meeting date, YYYY-MM-DD.")
    distance_miles: float | None = Field(
        None, description="Straight line, rounded to a tenth. Null in a ZIP answer, and when the location is approximate."
    )
    location_is_approximate: bool = Field(
        False, description="A decision about a private home, placed at a point inside its Census area."
    )
    source_url: str | None = None


class NearHome(BaseModel):
    matched: bool = Field(..., description="False when the point is in no Census area, or the ZIP isn't on record.")
    scope: Scope = "mile"
    radius_miles: float | None = None
    block_group_geoid: str | None = Field(None, description="The Census block group (12 digits): a few blocks, never the home.")
    block_geoid: str | None = Field(None, description="The reader's Census block (15 digits), for this one answer. Never saved.")
    tract_geoid: str | None = Field(None, description="The Census tract of that block (its first 11 digits).")
    area_name: str | None = Field(
        None,
        description="What that block is called, to stand after \"in\": by its streets with 10 or more homes, else its tract. Null when it isn't on record.",
    )
    governing: Body | None = Field(None, description="The city, town or county that governs there.")
    county: Body | None = None
    counts: dict[Kind, int] = {}
    items: list[NearItem] = []
    unavailable: list[Kind] = Field([], description="Kinds that couldn't be read just now. Not the same as none.")
    left_out: str | None = None


class ZipRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zip: str = Field(..., pattern=r"^[0-9]{5}$", description="A 5-digit ZIP code.")


class NamedBlock(BaseModel):
    geoid: str = Field(..., description="The 15-digit 2020 Census block.")
    name: str = Field(..., description='Its name by its streets, to stand after "in".')


class NamedArea(BaseModel):
    """A 2020 Census tract people live in inside the ZIP code."""

    geoid: str = Field(..., description="The 11-digit tract.")
    name: str = Field(..., description='Its part of town and main roads, or its number, to stand after "in".')
    latitude: float | None = Field(None, description="The middle of where its people live inside the ZIP code. Null when we hold no points.")
    longitude: float | None = None
    blocks: list[NamedBlock] = Field([], description="Its blocks of 10 or more homes we can name. Any other goes by the tract's name.")


class ZipAreas(BaseModel):
    matched: bool = Field(..., description="False when nobody lives in a ZIP area with that number.")
    zip: str
    areas: list[NamedArea] = []


class FindRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    place: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)] = Field(
        description='A U.S. street address, or two streets that meet ("Main St and 2nd Ave, Springfield IL"). Looked up once and not kept.'
    )


class FoundBlock(BaseModel):
    geoid: str = Field(..., description="The 15-digit 2020 Census block.")
    name: str | None = Field(None, description='Its name by its streets, to stand after "in". Null when they don\'t say where it is.')
    side: str | None = Field(None, description='Its side of the corner ("northeast"). Null for an address.')
    latitude: float = Field(..., description="The Census Bureau's own point inside the block, never the address.")
    longitude: float
    outline: list[list[tuple[float, float]]] = Field([], description="Its outer rings, as longitude and latitude.")


class NamedStreet(BaseModel):
    name: str
    lines: list[list[tuple[float, float]]] = Field(..., description="Its pieces near the blocks, as longitude and latitude.")


class FoundPlace(BaseModel):
    matched: bool
    kind: Literal["address", "corner"] | None = None
    label: str | None = Field(None, description="The address or corner as the Census Bureau matched it.")
    corner: tuple[float, float] | None = Field(None, description="Where the two streets meet, as longitude and latitude. Null for an address.")
    home: tuple[float, float] | None = Field(
        None, description="Where the address is, as longitude and latitude, for its own reader's map. Never kept. Null for a corner."
    )
    blocks: list[FoundBlock] = Field([], description="One block for an address, or the blocks that meet at a corner, from the north round.")
    streets: list[NamedStreet] = []


LEFT_OUT_MILE = (
    "Records with an exact location are here. A decision about a private home is placed at a point inside its Census area, "
    "never at the home. Meetings have no location, and most data center sites are known only by town, so they are left out. "
    "Shelters that keep their location private are never shown."
)
LEFT_OUT_NEIGHBORHOOD = (
    "We measure from the middle of your neighborhood, because we don't keep your location. " + LEFT_OUT_MILE
)
LEFT_OUT_ZIP = (
    "A ZIP code is an area, so these are places with your ZIP code in their address, not places within a mile. Use "
    "your location to see what is within a mile, with local decisions."
)

# {dist} is the distance in miles from $1 (latitude), $2 (longitude); {near} keeps rows in the box $3..$6 around it.
_NEAR = "{t}.latitude BETWEEN $3 AND $4 AND {t}.longitude BETWEEN $5 AND $6"
_DIST = (
    "(3958.8 * 2 * asin(least(1.0, sqrt(power(sin(radians({t}.latitude - $1::float8) / 2), 2) + cos(radians($1::float8)) "
    "* cos(radians({t}.latitude)) * power(sin(radians({t}.longitude - $2::float8) / 2), 2)))))"
)
_ADDRESS = "nullif(concat_ws(', ', nullif({t}.{col}, ''), nullif({t}.city, ''), nullif({t}.state_code, '')), '')"

# kind -> SELECT id, name, detail, phone, day, source_url, with {dist} and {where}. One row per record.
_FROM: dict[Kind, str] = {
    "health": (
        "SELECT h.care_location_id AS id, h.name, " + _ADDRESS.format(t="h", col="address") + " AS detail, h.phone, "
        "NULL::text AS day, coalesce(h.website_url, h.source_url) AS source_url, {dist} AS miles FROM care_location h WHERE {where}"
    ),
    "food": (
        "SELECT h.resource_id AS id, h.name, " + _ADDRESS.format(t="h", col="address") + " AS detail, h.phone, "
        "NULL::text AS day, coalesce(h.website_url, h.source_url) AS source_url, {dist} AS miles FROM homeless_resource h "
        "WHERE {where} AND NOT h.location_withheld AND h.resource_type IN "
        "('food_pantry', 'foodbank', 'soup_kitchen', 'community_fridge', 'emergency_food') "
        # Feed America files hospices, dialysis centers and apartment blocks under food pantries, many placed at their ZIP
        # code's center. Its rows with a directory page of their own are the real pantries (#4281).
        "AND (h.source <> 'feedam' OR h.website_url IS NOT NULL)"
    ),
    "shelter": (
        "SELECT h.resource_id AS id, h.name, " + _ADDRESS.format(t="h", col="address") + " AS detail, h.phone, "
        "NULL::text AS day, coalesce(h.website_url, h.source_url) AS source_url, {dist} AS miles FROM homeless_resource h "
        "WHERE {where} AND NOT h.location_withheld AND h.resource_type = 'shelter'"
    ),
    "jobs": (
        "SELECT h.resource_id AS id, h.name, " + _ADDRESS.format(t="h", col="address_line1") + " AS detail, h.phone, "
        "NULL::text AS day, h.website_url AS source_url, {dist} AS miles FROM job_resource h WHERE {where}"
    ),
}
_MILE_ONLY: dict[Kind, str] = {
    # A decision's own place: an address, a building, a park or a crossing. A road, a neighborhood or a whole town is no
    # point. The place's address isn't returned: it can be someone's home.
    "decision": (
        "SELECT DISTINCT ON (d.event_decision_id) d.event_decision_id AS id, d.headline AS name, d.decision_statement, "
        "nullif(concat_ws(' · ', nullif(d.jurisdiction_name, ''), nullif(d.outcome, '')), '') AS detail, NULL::text AS phone, "
        "CASE WHEN m.meeting_date ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}' THEN left(m.meeting_date, 10) END AS day, "
        "NULL::text AS source_url, d.state_code, d.jurisdiction_name, h.jurisdiction_type, "
        "h.location_is_approximate AS location_is_approximate, {dist} AS miles "
        "FROM event_place_geocoded h "
        "JOIN event_decision_place p ON p.place_id = h.place_id "
        # A place slug repeats across meetings: the place must be from the decision's own meeting (#5459).
        "JOIN event_decision d ON d.event_decision_id = p.event_decision_id AND d.analysis_id = h.analysis_id "
        "LEFT JOIN event_meeting m ON m.c1_event_id = d.c1_event_id "
        "WHERE {where} AND nullif(d.headline, '') IS NOT NULL "
        "AND h.place_type IN ('street_address', 'facility', 'park', 'campus', 'intersection') "
        # a public place of its own comes before a home's area
        "ORDER BY d.event_decision_id, location_is_approximate, miles"
    ),
    "data_center": (
        "SELECT h.data_center_site_id AS id, h.site_name AS name, "
        "nullif(concat_ws(' · ', nullif(h.operator, ''), nullif(h.status, '')), '') AS detail, NULL::text AS phone, "
        "NULL::text AS day, h.source_url, {dist} AS miles FROM data_center_site h "
        "WHERE {where} AND h.is_listed AND h.coordinate_precision IN ('exact', 'address')"
    ),
}


def web_link(value: str | None) -> str | None:
    """A source's web address as a link. Some lists write "NOT AVAILABLE" or leave out "https://"."""
    text = (value or "").strip()
    if _HTTP_RE.match(text):
        return text
    return f"https://{text}" if _DOMAIN_RE.match(text) else None


def decision_name(row: Any) -> str:
    """A decision's headline as its own page shows it: private names shortened, street addresses masked (#1468)."""
    place = row["jurisdiction_name"]
    school = is_school_board(place, row["jurisdiction_type"])
    return redact_headline(row["name"], row["decision_statement"], row["state_code"], place, school) or "Local decision"


def mile_sql(kind: Kind) -> str:
    """``PER_KIND`` of a kind within the radius ($7), each row with the whole count: decisions newest first, places nearest."""
    inner = {**_FROM, **_MILE_ONLY}[kind].format(dist=_DIST.format(t="h"), where=_NEAR.format(t="h"))
    order = "day DESC NULLS LAST, miles" if kind == "decision" else "miles"
    return (
        f"SELECT *, count(*) OVER () AS total FROM ({inner}) near WHERE miles <= $7::float8 "
        f"ORDER BY {order}, name, id LIMIT {PER_KIND}"
    )


def zip_sql(kind: Kind) -> str:
    inner = _FROM[kind].format(dist="NULL::float8", where="left(h.zip, 5) = $1")
    return f"SELECT *, count(*) OVER () AS total FROM ({inner}) near ORDER BY name, id LIMIT {PER_KIND}"


def box(lat: float, lon: float, miles: float) -> tuple[float, float, float, float]:
    """(south, north, west, east) around a point, a little wider than the circle."""
    dlat = miles / MILES_PER_DEGREE * 1.02
    dlon = dlat / max(math.cos(math.radians(lat)), 0.01)
    return lat - dlat, lat + dlat, lon - dlon, lon + dlon


async def _collect(answer: NearHome, kinds: Sequence[Kind], sql_of: Any, args: tuple[Any, ...]) -> None:
    """Fill the answer kind by kind, concurrently. One that can't be read is named in ``unavailable``, never shown as none."""
    if not kinds:
        return
    try:
        pool = await get_db_pool()
    except (asyncpg.PostgresError, OSError, RuntimeError) as e:
        logger.warning("near home: the database could not be reached ({})", type(e).__name__)
        answer.unavailable.extend(kinds)
        return

    async def _one(kind: Kind) -> list[Any]:
        async with pool.acquire() as conn:
            return await fetch_places(conn, sql_of(kind), *args)

    # The names an official may keep are read beside the query, not before it (#6054). Both are in before a name is shown.
    names = [ensure_officials()] if "decision" in kinds else []
    results = await asyncio.gather(*(_one(kind) for kind in kinds), *names, return_exceptions=True)
    if names and isinstance(failed := results.pop(), BaseException):
        raise failed
    for kind, res in zip(kinds, results, strict=True):
        if isinstance(res, BaseException):
            if not isinstance(res, (asyncpg.PostgresError, OSError)):
                raise res
            # The error text could quote a value, so only its type is logged.
            logger.warning("near home: {} could not be read ({})", kind, type(res).__name__)
            answer.unavailable.append(kind)
            continue
        rows = res
        answer.counts[kind] = int(rows[0]["total"]) if rows else 0
        answer.items.extend(
            NearItem(
                location_is_approximate=(approximate := kind == "decision" and bool(r["location_is_approximate"])),
                kind=kind,
                id=str(r["id"]),
                name=decision_name(r) if kind == "decision" else r["name"] or "Unnamed",
                detail=r["detail"],
                phone=r["phone"],
                day=r["day"],
                distance_miles=None if approximate or r["miles"] is None else round(float(r["miles"]), 1),
                source_url=web_link(r["source_url"]),
            )
            for r in rows
        )


async def collect_around(
    answer: NearHome, lat: float, lon: float, miles: float, kinds: Sequence[Kind] | None = None
) -> None:
    """Fill the answer with requested (default: every) kind of record within ``miles`` of a point."""
    chosen: Sequence[Kind] = [*_MILE_ONLY, *_FROM] if kinds is None else kinds
    await _collect(answer, chosen, mile_sql, (lat, lon, *box(lat, lon, miles), miles))


async def zip_on_record(zip_code: str) -> bool:
    """Is this a ZIP code area we hold? True when that can't be read, so an outage never reads as a wrong ZIP."""
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return await conn.fetchval(_ZIP_SQL, zip_code) is not None
    except (asyncpg.PostgresError, OSError, RuntimeError) as e:
        logger.warning("near home: the ZIP list could not be read ({})", type(e).__name__)
        return True


async def area_name(block_geoid: str | None) -> str | None:
    """The block's name for this one answer. A name that can't be read is left out; the rest of the answer stands."""
    if not block_geoid:
        return None
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return await conn.fetchval(_AREA_NAME_SQL, [block_geoid, block_geoid[:11]])
    except (asyncpg.PostgresError, OSError, RuntimeError) as e:
        logger.warning("near home: the area's name could not be read ({})", type(e).__name__)
        return None


@router.post("/areas", response_model=ZipAreas)
async def zip_areas(body: ZipRequest, response: Response) -> ZipAreas:
    """The Census areas people live in inside a ZIP code, each with its name. The ZIP is not kept."""
    response.headers["Cache-Control"] = "no-store"
    with tracer.start_as_current_span("near-home.areas"):  # never the ZIP
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_AREAS_SQL, body.zip)
        except (asyncpg.PostgresError, OSError, RuntimeError) as e:
            logger.warning("near home: the ZIP's areas could not be read ({})", type(e).__name__)
            raise HTTPException(status_code=503, detail="The map is unavailable right now.") from None
    areas = {
        r["area_geoid"]: NamedArea(geoid=r["area_geoid"], name=r["area_name"], latitude=r["latitude"], longitude=r["longitude"])
        for r in rows
        if r["area_kind"] == "tract"
    }
    for r in rows:
        if r["area_kind"] == "block" and r["tract_geoid"] in areas:
            areas[r["tract_geoid"]].blocks.append(NamedBlock(geoid=r["area_geoid"], name=r["area_name"]))
    return ZipAreas(matched=bool(areas), zip=body.zip, areas=list(areas.values()))


async def _own_block(own: dict[str, Any]) -> list[block_finder.Block]:
    """An address's block. The geocoder already gave it with its middle point, so it stands when the map service is down."""
    try:
        if found := await block_finder.block_by_geoid(str(own["GEOID"])):
            return found
    except httpx.HTTPError as exc:
        logger.warning("near home: the Census block outline failed ({})", type(exc).__name__)
    return [block_finder.Block(str(own["GEOID"]), float(own["INTPTLAT"]), float(own["INTPTLON"]), [])]


@router.post("/find", response_model=FoundPlace)
async def find_block(body: FindRequest, response: Response) -> FoundPlace:
    """The Census block of an address, or the blocks that meet at an intersection. What the reader typed is not kept."""
    response.headers["Cache-Control"] = "no-store"
    with tracer.start_as_current_span("near-home.find"):  # never what was typed or found
        try:
            match = await census_address(body.place, layers=BLOCKS)
            if match is None:
                return FoundPlace(matched=False)
            at = (float(match["coordinates"]["x"]), float(match["coordinates"]["y"]))
            corner = " & " in str(match["matchedAddress"])
            sides: dict[str, str] = {}
            if corner:
                blocks = await block_finder.blocks_at(at)
                sides = block_finder.sides_of(at, blocks)
                blocks = sorted((b for b in blocks if b.geoid in sides), key=lambda b: block_finder.SIDES.index(sides[b.geoid]))
            else:
                own = next(iter((match.get("geographies") or {}).get(BLOCKS) or []), None)
                blocks = await _own_block(own) if own else []
            if not blocks:
                return FoundPlace(matched=False)
            try:
                streets = await block_finder.streets_around(blocks)
            except (httpx.HTTPError, ValueError) as exc:  # the blocks still stand, without their names
                logger.warning("near home: the Census streets failed ({})", type(exc).__name__)
                streets = []
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as exc:
            # A web error's text holds the request's URL, and so what was typed: log and send only its type.
            logger.warning("near home: the block lookup failed ({})", type(exc).__name__)
            raise HTTPException(status_code=503, detail="The lookup is unavailable right now.") from None
        centre = at if corner else (blocks[0].longitude, blocks[0].latitude)
        # Off the main loop: a big rural block takes a second to measure.
        names = await asyncio.to_thread(lambda: {b.geoid: block_finder.block_name(b, streets) for b in blocks})
        return FoundPlace(
            matched=True,
            kind="corner" if corner else "address",
            label=address_label(str(match["matchedAddress"])),
            corner=at if corner else None,
            home=None if corner else at,
            blocks=[
                FoundBlock(
                    geoid=b.geoid,
                    name=names[b.geoid],
                    side=sides.get(b.geoid),
                    latitude=b.latitude,
                    longitude=b.longitude,
                    outline=b.rings,
                )
                for b in blocks
            ],
            streets=[NamedStreet(name=s.name, lines=s.lines) for s in block_finder.near_pieces(streets, centre)],
        )


@router.post("", response_model=NearHome)
async def near_home(body: NearHomeRequest, response: Response) -> NearHome:
    """Records near a point, or with a ZIP code in their address. Nothing the reader sends is kept."""
    response.headers["Cache-Control"] = "no-store"
    with tracer.start_as_current_span("near-home") as span:
        # Never the ZIP, the point, the block or the block group.
        if body.zip is not None:
            span.set_attribute("near_home.scope", "zip")
            if not await zip_on_record(body.zip):
                return NearHome(matched=False, scope="zip")
            answer = NearHome(matched=True, scope="zip", left_out=LEFT_OUT_ZIP)
            await _collect(answer, list(_FROM), zip_sql, (body.zip,))
            return answer

        lat, lon = body.latitude, body.longitude
        span.set_attribute("near_home.scope", "mile")
        try:
            geos = await census_point(lat, lon, (*LAYERS, BLOCK_GROUPS, BLOCKS))
        except (httpx.HTTPError, ValueError, AttributeError, TypeError) as exc:
            # A web error's text holds the request's URL, and so the point: log and send only its type.
            logger.warning("near home: the Census lookup failed ({})", type(exc).__name__)
            raise HTTPException(status_code=503, detail="The lookup is unavailable right now.") from None
        span.set_attribute("near_home.matched", geos is not None)
        if geos is None:
            return NearHome(matched=False)

        _basis, gov, county = pick_bodies(geos)
        ours = await lookup([str(r["GEOID"]) for r in (gov, county) if r])
        block = next((g for g in geos.get(BLOCK_GROUPS) or [] if g.get("GEOID")), None)
        home_block = next((str(g["GEOID"]) for g in geos.get(BLOCKS) or [] if len(str(g.get("GEOID") or "")) == 15), None)
        answer = NearHome(
            matched=True,
            radius_miles=float(body.radius_miles),
            block_group_geoid=str(block["GEOID"]) if block else None,
            block_geoid=home_block,
            tract_geoid=home_block[:11] if home_block else None,
            area_name=await area_name(home_block),
            governing=to_body(gov, ours),
            county=to_body(county, ours),
            left_out=LEFT_OUT_MILE,
        )
        await collect_around(answer, lat, lon, float(body.radius_miles))
        return answer
