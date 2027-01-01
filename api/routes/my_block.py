"""``POST /api/my-block`` (#5848): what our maps hold in a reader's neighborhood, ZIP and town, and how much at each level.

The area arrives in the body, so it is in no URL, access log or browser history, and it is never logged, put on a span, cached
or returned. ``public.nearby_place`` holds cameras, data centers, services, crashes and nonprofits, and ``public.outdoor_place``
parks, bike routes, parking and bus stops. Places start at the few blocks around the reader (the Census block group): we hold no
outlines of single blocks. The clips of ``POST /api/reels/near`` do have a block level.

What the answer says rather than hides: ``undated`` kinds can't be filtered by time; ``wider_only`` kinds are known by ZIP and
town, never by neighborhood (nonprofits, by their mailing address); a level's ``known_by_town_only`` says how many of its records
the narrower levels leave out; and an ``unavailable`` kind couldn't be read, which is not the same as none.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Annotated, Any, Literal, get_args

from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.content_safety import is_unsafe
from api.routes.near_home import web_link
from api.routes.reels_near import area_codes, digits
from api.routes.search_postgres import get_db_pool
from api.ttl_cache import cached_call

router = APIRouter(prefix="/my-block", tags=["my-block"])
tracer = trace.get_tracer(__name__)

Level = Literal["block_group", "tract", "zip", "place"]
PlaceKind = Literal["camera", "data_center", "food", "shelter", "health", "jobs", "crash", "nonprofit"]
OutdoorKind = Literal[
    "park", "playground", "dog_park", "nature_reserve", "sports_field", "bike_path", "bike_lane", "bike_parking", "parking",
    "bus_stop", "ev_charging",
]  # fmt: skip
Kind = PlaceKind | OutdoorKind
PLACE_KINDS: tuple[str, ...] = get_args(PlaceKind)
OUTDOOR_KINDS: tuple[str, ...] = get_args(OutdoorKind)
KINDS = PLACE_KINDS + OUTDOOR_KINDS
#: The kinds with a date of their own. The rest are what stands there now.
DATED = ("crash",)
METERS_PER_MILE = 1609.344
#: Known by the ZIP and town of a mailing address alone, so the levels inside a ZIP say nothing about them.
WIDER_ONLY = ("nonprofit",)
_NARROW = ("block_group", "tract")

_WHERE: dict[str, str] = {
    "block_group": "x.block_group_geoid = $1",
    "tract": "x.tract_geoid = $1",
    "zip": "x.zip = $1",
    # A township is matched by its own boundary, and a county's places are those in its towns too.
    "place": "(x.jurisdiction_id = $1 OR x.town_jurisdiction_id = $1 OR x.county_jurisdiction_id = $1)",
}
# A crash's day is the first of its month, so a time filter keeps whole months.
_SINCE = "($3::date IS NULL OR x.day IS NULL OR x.day >= date_trunc('month', $3::date)::date)"
_PLACE_COUNT = (
    "SELECT x.kind, count(*) AS total, count(*) FILTER (WHERE NOT x.is_exact) AS loose FROM nearby_place x "
    "WHERE {where} AND x.kind = ANY($2::text[]) AND " + _SINCE + " GROUP BY 1"
)
_PLACE_ITEMS = (
    "SELECT * FROM (SELECT x.kind, x.nearby_place_id AS id, x.name, x.detail, x.master_org_id, x.latitude, x.longitude, x.day, "
    "x.source_url, x.attribution, row_number() OVER (PARTITION BY x.kind ORDER BY x.day DESC NULLS LAST, x.name NULLS LAST, "
    "x.nearby_place_id) AS n FROM nearby_place x WHERE {where} AND x.kind = ANY($2::text[]) AND " + _SINCE + ") i "
    "WHERE i.n <= $4 ORDER BY i.kind, i.n"
)
_OUTDOOR_COUNT = (
    "SELECT x.kind, count(*) AS total, sum(x.parking_spaces) AS spaces, count(x.parking_spaces) AS with_spaces, "
    "sum(x.parking_spaces) FILTER (WHERE x.access = 'permit') AS permit, "
    "sum(x.parking_spaces) FILTER (WHERE x.access = 'customers') AS customers, "
    "sum(x.length_m) AS meters FROM outdoor_place x WHERE {where} AND x.kind = ANY($2::text[]) GROUP BY 1"
)
_OUTDOOR_ITEMS = (
    "SELECT * FROM (SELECT x.kind, x.outdoor_place_id AS id, x.name, x.sport, x.parking_type, x.access, x.has_fee, x.latitude, "
    "x.longitude, x.parking_spaces, x.accessible_spaces, x.line_geojson, x.source_url, x.attribution, row_number() OVER "
    "(PARTITION BY x.kind ORDER BY x.name NULLS LAST, x.parking_spaces DESC NULLS LAST, coalesce(x.area_sq_m, x.length_m) DESC "
    "NULLS LAST, x.outdoor_place_id) AS n FROM outdoor_place x WHERE {where} AND x.kind = ANY($2::text[])) i "
    "WHERE i.n <= $3 ORDER BY i.kind, i.n"
)
_SPAN_SQL = "SELECT min(day) AS oldest, max(day) AS newest FROM nearby_place WHERE kind = 'crash'"


class MyBlockRequest(BaseModel):
    """The narrowest area the reader's device or saved neighborhood gives. The wider ones are worked out from it."""

    model_config = ConfigDict(extra="forbid")

    #: A Census block is taken for the block group around it.
    block: Annotated[str | None, digits(15)] = None
    block_group: Annotated[str | None, digits(12)] = None
    tract: Annotated[str | None, digits(11)] = None
    zip: Annotated[str | None, digits(5)] = None
    #: The town's ``jurisdiction_id``.
    place: str | None = Field(None, min_length=1, max_length=120)
    #: The level to list. Left out: the narrowest one that holds anything.
    level: Level | None = None
    kinds: list[Kind] = Field(default=list(KINDS), min_length=1)
    since: date | None = Field(None, description="Crashes are filtered by whole month. Other kinds have no date: see undated.")
    #: How many of each kind are listed. 0 returns counts only.
    limit: int = Field(5, ge=0, le=500)
    #: When false and ``level`` is set, only count that requested level.
    counts_all_levels: bool = Field(True, description="When false and level is set, only count the requested level.")

    @model_validator(mode="after")
    def _one_area(self) -> MyBlockRequest:
        if sum(x is not None for x in (self.block, self.block_group, self.tract)) > 1:
            raise ValueError("Send the narrowest one of block, block_group and tract.")
        if not any((self.block, self.block_group, self.tract, self.zip, self.place)):
            raise ValueError("Send an area.")
        return self


class MyBlockItem(BaseModel):
    kind: Kind
    id: str
    name: str | None = Field(None, description="Null when the source has none, as for most cameras and parking areas.")
    detail: str | None = None
    organization_id: str | None = Field(None, description="A nonprofit's page on our site.")
    latitude: float | None = Field(None, description="Null when only the ZIP or town is known, as for every nonprofit and most data centers.")
    longitude: float | None = None
    day: str | None = Field(None, description="YYYY-MM-DD. A crash's is the first of its month.")
    parking_spaces: int | None = Field(None, description="Only where the map records it. Never estimated.")
    accessible_spaces: int | None = None
    line_geojson: str | None = Field(None, description="A bike path's or lane's line.")
    source_url: str | None = None
    attribution: str | None = None


class MyBlockLevel(BaseModel):
    level: Level
    counts: dict[Kind, int] = Field(default_factory=dict, description="Every kind asked and read; 0 is none. See wider_only.")
    known_by_town_only: dict[Kind, int] = Field(
        default_factory=dict, description="How many of counts are known by ZIP or town alone, so the narrower levels leave them out."
    )
    parking_spaces: int | None = Field(None, description="Spaces in the parking areas that record a number; null when none does.")
    parking_areas_with_spaces: int = 0
    parking_spaces_by_permit: int = Field(0, description="Of parking_spaces, those the map marks as by permit.")
    parking_spaces_for_customers: int = Field(0, description="Of parking_spaces, those the map marks as for customers.")
    bike_miles: float | None = Field(None, description="Miles of mapped bike paths and lanes, each side of a road counted once.")


class MyBlock(BaseModel):
    #: The level ``items`` are about; null when no level holds anything and none was asked for.
    level: Level | None = None
    #: Narrowest first. Only levels the request's area reaches.
    levels: list[MyBlockLevel] = Field(default_factory=list)
    items: list[MyBlockItem] = Field(default_factory=list)
    undated: list[Kind] = Field(default_factory=list, description="Kinds ``since`` can't filter, because they have no date.")
    wider_only: list[Kind] = Field(
        default_factory=list, description="Kinds asked that are counted by ZIP and town, never for a block group or a tract."
    )
    unavailable: list[Kind] = Field(default_factory=list, description="Kinds that couldn't be read. Not the same as none.")
    newest: dict[Kind, str] = Field(default_factory=dict, description="The newest day a dated kind has anywhere.")
    oldest: dict[Kind, str] = Field(default_factory=dict, description="The oldest day a dated kind has anywhere.")


def _outdoor_detail(r: Any) -> str | None:
    fee = {True: "paid", False: "free"}.get(r["has_fee"])
    who = {"customers": "for customers", "permit": "by permit"}.get(r["access"] or "")
    return " · ".join(x for x in (r["sport"], (r["parking_type"] or "").replace("_", " "), who, fee) if x) or None


def _item(r: Any) -> MyBlockItem:
    row = dict(r)
    outdoor = row["kind"] in OUTDOOR_KINDS
    return MyBlockItem(
        kind=row["kind"], id=row["id"], name=row["name"], detail=_outdoor_detail(row) if outdoor else row["detail"],
        organization_id=row.get("master_org_id"), latitude=row["latitude"], longitude=row["longitude"],
        day=row["day"].isoformat() if row.get("day") else None, parking_spaces=row.get("parking_spaces"),
        accessible_spaces=row.get("accessible_spaces"), line_geojson=row.get("line_geojson"), source_url=web_link(row["source_url"]),
        attribution=row["attribution"],
    )  # fmt: skip


@router.post("", response_model=MyBlock)
async def my_block(body: MyBlockRequest, response: Response) -> MyBlock:
    """What our maps hold around the reader, counted at every level and listed for one."""
    response.headers["Cache-Control"] = "no-store"
    asked = {t: [k for k in ks if k in body.kinds] for t, ks in (("nearby", PLACE_KINDS), ("outdoor", OUTDOOR_KINDS))}
    answer = MyBlock(
        undated=[k for k in KINDS if body.since and k in body.kinds and k not in DATED],
        wider_only=[k for k in WIDER_ONLY if k in body.kinds],
    )

    def here(table: str, level: str) -> list[str]:
        """The kinds of a table that this level can speak for."""
        return [k for k in asked[table] if level not in _NARROW or k not in WIDER_ONLY]

    def unread(table: str, exc: Exception) -> None:
        # The type only: an error's text can hold the reader's area.
        logger.warning("my block: {} places could not be read ({})", table, type(exc).__name__)
        answer.unavailable.extend(k for k in asked[table] if k not in answer.unavailable)
        asked[table] = []

    with tracer.start_as_current_span("my-block") as span:
        # The level only: never the area, its code or the town (reader privacy).
        span.set_attribute("my_block.level_asked", body.level or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                areas = {level: code for level, code in await area_codes(conn, body) if level != "block"}
            target_levels: list[Level] = (
                [body.level]
                if (not body.counts_all_levels and body.level is not None and body.level in areas)
                else list(areas)
            )
            answer.levels = [MyBlockLevel(level=level) for level in target_levels]

            async def _fetch_count(table: str, lv: MyBlockLevel, kinds: list[str]) -> tuple[str, MyBlockLevel, Any]:
                sql = (_PLACE_COUNT if table == "nearby" else _OUTDOOR_COUNT).format(where=_WHERE[lv.level])
                args = [areas[lv.level], kinds, *([body.since] if table == "nearby" else [])]
                async with pool.acquire() as conn:
                    return table, lv, await conn.fetch(sql, *args)

            count_tasks = [
                _fetch_count(table, lv, kinds)
                for table in asked
                for lv in answer.levels
                if (kinds := here(table, lv.level))
            ]

            async def _read_crash_span() -> tuple[str, str] | None:
                async def _query() -> tuple[str, str] | None:
                    async with pool.acquire() as conn:
                        span_row = await conn.fetchrow(_SPAN_SQL)
                    if span_row and span_row["newest"]:
                        return span_row["oldest"].isoformat(), span_row["newest"].isoformat()
                    return None

                return await cached_call(("my_block", "crash_span"), 3600.0, _query)

            want_span = "crash" in asked["nearby"]
            gathered = await asyncio.gather(
                *count_tasks,
                *([_read_crash_span()] if want_span else []),
                return_exceptions=True,
            )
            count_results = gathered[: len(count_tasks)]
            span_result = gathered[-1] if want_span else None

            failed_tables: dict[str, Exception] = {}
            rows_by_table: dict[str, list[tuple[MyBlockLevel, list[Any]]]] = {"nearby": [], "outdoor": []}
            for task_meta, res in zip(
                [
                    (table, lv)
                    for table in asked
                    for lv in answer.levels
                    if here(table, lv.level)
                ],
                count_results,
                strict=True,
            ):
                table, lv = task_meta
                if isinstance(res, BaseException):
                    if not isinstance(res, Exception):
                        raise res
                    failed_tables.setdefault(table, res)
                    continue
                _, _, rows = res
                rows_by_table[table].append((lv, rows))

            for table in ("nearby", "outdoor"):
                if table in failed_tables:
                    unread(table, failed_tables[table])
                    continue
                for lv, rows in rows_by_table[table]:
                    lv.counts.update({k: 0 for k in here(table, lv.level)})
                    lv.counts.update({r["kind"]: int(r["total"]) for r in rows})
                    if table == "nearby":
                        loose = {r["kind"]: int(r["loose"]) for r in rows if r["kind"] not in WIDER_ONLY}
                        lv.known_by_town_only = {k: n for k, n in loose.items() if n}
                    if table == "outdoor":
                        for r in rows:
                            if r["kind"] == "parking" and r["with_spaces"]:
                                lv.parking_spaces, lv.parking_areas_with_spaces = int(r["spaces"]), int(r["with_spaces"])
                                lv.parking_spaces_by_permit = int(r["permit"] or 0)
                                lv.parking_spaces_for_customers = int(r["customers"] or 0)
                        meters = sum(float(r["meters"] or 0) for r in rows if r["kind"] in ("bike_path", "bike_lane"))
                        lv.bike_miles = round(meters / METERS_PER_MILE, 1) if meters else None

            if want_span:
                if isinstance(span_result, BaseException):
                    logger.warning("my block: the years of the crashes could not be read ({})", type(span_result).__name__)
                elif span_result:
                    answer.oldest["crash"], answer.newest["crash"] = span_result

            answer.level = body.level or next((lv.level for lv in answer.levels if any(lv.counts.values())), None)
            if body.limit > 0 and answer.level in areas:
                item_specs = [
                    (table, kinds)
                    for table in asked
                    if (kinds := here(table, answer.level))
                ]

                async def _fetch_items(table: str, kinds: list[str]) -> list[Any]:
                    sql = (_PLACE_ITEMS if table == "nearby" else _OUTDOOR_ITEMS).format(where=_WHERE[answer.level])
                    args = [areas[answer.level], kinds, *([body.since] if table == "nearby" else []), body.limit]
                    async with pool.acquire() as conn:
                        return await conn.fetch(sql, *args)

                item_results = await asyncio.gather(
                    *(_fetch_items(table, kinds) for table, kinds in item_specs),
                    return_exceptions=True,
                )
                for (table, _), res in zip(item_specs, item_results, strict=True):
                    if isinstance(res, BaseException):
                        if not isinstance(res, Exception):
                            raise res
                        unread(table, res)
                        continue
                    answer.items.extend(_item(r) for r in res if not is_unsafe(r["name"]))
        except Exception as exc:  # noqa: BLE001 - the reader gets an "unavailable" answer, not an error page
            logger.error("my block failed: {}", type(exc).__name__)
            span.set_attribute("my_block.failed", type(exc).__name__)
            raise HTTPException(status_code=503, detail="My block is unavailable right now.") from None
        span.set_attribute("my_block.level", answer.level or "")
        return answer
