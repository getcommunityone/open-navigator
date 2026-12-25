"""
Things to go to in a place (#4223): ``GET /api/events`` and ``GET /api/places/{jurisdiction_id}/events``.

Both read ``public.local_event``: shows at public venues and events nonprofits publish on their own sites. Public meetings
are never here; they stay under Meetings. Only events dated today or later are served, soonest first, and an empty list
means we hold none, not that none are happening.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import safe_sql
from api.place_scope import PLACE_BY_NAME_SQL, clean_place_id, place_by_id
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["events"])
tracer = trace.get_tracer(__name__)

# ticketmaster: Ticketmaster shows, at our public venues only (#4556).
HostKind = Literal["venue", "ticketmaster", "nonprofit", "city"]

COVERAGE_GAP_TABLE = "bronze.local_event_coverage_gap"

CREATE_COVERAGE_GAP_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {COVERAGE_GAP_TABLE} (
    jurisdiction_id text PRIMARY KEY,
    state_code      text NOT NULL,
    place_name      text,
    first_seen_at   timestamptz NOT NULL DEFAULT now(),
    last_seen_at    timestamptz NOT NULL DEFAULT now(),
    hit_count       integer NOT NULL DEFAULT 1,
    status          text NOT NULL DEFAULT 'pending'
)
"""

UPSERT_COVERAGE_GAP_SQL = f"""
INSERT INTO {COVERAGE_GAP_TABLE} (jurisdiction_id, state_code, place_name, first_seen_at, last_seen_at, hit_count, status)
VALUES ($1, $2, $3, now(), now(), 1, 'pending')
ON CONFLICT (jurisdiction_id) DO UPDATE SET
    hit_count = {COVERAGE_GAP_TABLE}.hit_count + 1,
    last_seen_at = now(),
    place_name = coalesce(EXCLUDED.place_name, {COVERAGE_GAP_TABLE}.place_name)
"""


async def record_coverage_gap(conn: Any, place: Any) -> bool:
    """Record a deduplicated, privacy-safe gap row when a place has 0 upcoming local events (#5094).

    Never stores IP, headers, user agent, or session data. Best-effort: failures are logged and never
    break the public events response.
    """
    jid = place["jurisdiction_id"]
    state_code = (place.get("state_code") or "").strip().upper()
    place_name = place.get("name")
    if not jid or not state_code:
        return False
    try:
        try:
            await conn.execute(UPSERT_COVERAGE_GAP_SQL, jid, state_code, place_name)
        except asyncpg.exceptions.UndefinedTableError:
            await conn.execute(CREATE_COVERAGE_GAP_TABLE_SQL)
            await conn.execute(UPSERT_COVERAGE_GAP_SQL, jid, state_code, place_name)
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning("local_events.coverage_gap failed for {}: {}", jid, e)
        return False


class LocalEvent(BaseModel):
    local_event_id: str
    host_kind: HostKind
    host_name: str = Field(..., description="The venue, nonprofit or city putting it on.")
    title: str
    event_date: date
    event_end_date: date | None = Field(None, description="The last day of a multi-day event the source prints as a range; event_date is the first day.")
    date_inferred: bool = Field(False, description="The source printed no year; we worked it out from the weekday and the day we read it.")
    start_time: str | None = Field(None, description="HH:MM, local time, as the source prints it.")
    location: str | None = None
    ticket_url: str | None = None
    source_url: str = Field(..., description="The host's own page or feed the event was read from.")
    fetched_at: datetime = Field(..., description="When that source was last read.")
    jurisdiction_id: str | None = None
    place_name: str | None = Field(None, description="The city or town it is in, when known.")
    state_code: str
    more_dates: int = Field(
        0,
        description="Later dates of the same event, by the same host, in this scope (a weekly market, a nightly show). "
        "The list shows a repeating event once, on its next date (#4426).",
    )


class LocalEvents(BaseModel):
    events: list[LocalEvent] = []
    total: int = Field(0, description="Upcoming events in this scope, before the limit.")
    jurisdiction_id: str | None = Field(None, description="The place the list was narrowed to, when one was asked for.")


_COLS = """
    e.local_event_id, e.host_kind, e.host_name, e.title, e.event_date, e.event_end_date, e.date_inferred, e.start_time, e.location,
    e.ticket_url, e.source_url, e.fetched_at, e.jurisdiction_id, j.name AS place_name, e.state_code
"""

# One event, many dates: the same title from the same host in the same place (#4426).
SERIES_KEY = "e.host_kind, e.host_name, coalesce(e.jurisdiction_id, ''), lower(e.title)"
_ORDER = "e.event_date, e.start_time NULLS LAST, e.title, e.local_event_id"


def events_sql(
    *, jurisdiction_id: str | None, state: str | None, kind: str | None, limit: int
) -> tuple[str, list[Any]]:
    """The list query and its parameters.

    A repeating event (a weekly market, a nightly show) is listed once, on its next date, with ``more_dates`` counting
    its later dates; dates inside a run the host prints as a range are part of that run, not more dates. ``total``
    counts the events after that, over the whole scope, before the limit.
    """
    where = ["coalesce(e.event_end_date, e.event_date) >= current_date", safe_sql("e.title", "e.host_name")]
    params: list[Any] = []
    for column, value in (("jurisdiction_id", jurisdiction_id), ("state_code", state), ("host_kind", kind)):
        if value:
            params.append(value)
            where.append(f"e.{column} = ${len(params)}")
    params.append(limit)
    sql = (
        "WITH up AS ("
        f"SELECT {_COLS}, "
        f"row_number() OVER (PARTITION BY {SERIES_KEY} ORDER BY {_ORDER}) AS series_n, "
        f"first_value(coalesce(e.event_end_date, e.event_date)) OVER (PARTITION BY {SERIES_KEY} ORDER BY {_ORDER}) "
        "AS series_first_end "
        "FROM local_event e LEFT JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id "
        f"WHERE {' AND '.join(where)}"
        "), counted AS ("
        "SELECT up.*, count(*) FILTER (WHERE up.event_date > up.series_first_end) "
        "OVER (PARTITION BY up.host_kind, up.host_name, coalesce(up.jurisdiction_id, ''), lower(up.title)) AS more_dates "
        "FROM up"
        ") "
        "SELECT local_event_id, host_kind, host_name, title, event_date, event_end_date, date_inferred, start_time, "
        "location, ticket_url, source_url, fetched_at, jurisdiction_id, place_name, state_code, more_dates, "
        "count(*) OVER () AS total FROM counted WHERE series_n = 1 "
        f"ORDER BY event_date, start_time NULLS LAST, title, local_event_id LIMIT ${len(params)}"
    )
    return sql, params


async def _read(conn: Any, **scope: Any) -> LocalEvents:
    sql, params = events_sql(**scope)
    try:
        rows = await conn.fetch(sql, *params)
    except asyncpg.exceptions.UndefinedTableError as e:
        logger.warning("local_events: local_event isn't published here yet ({})", e)
        rows = []
    return LocalEvents(
        events=[LocalEvent(**{k: v for k, v in dict(r).items() if k != "total"}) for r in rows],
        total=rows[0]["total"] if rows else 0,
        jurisdiction_id=scope["jurisdiction_id"],
    )


@router.get("/events", response_model=LocalEvents)
async def list_events(
    state: str | None = Query(None, description="2-letter state code."),
    city: str | None = Query(None, description="Place name within the state."),
    kind: HostKind | None = Query(None, description="Only events put on by this kind of host."),
    limit: int = Query(50, ge=1, le=200),
) -> LocalEvents:
    """
    Upcoming events everywhere we hold them, in a state, or in one city or town.

    Example:
        GET /api/events?state=AL&city=Tuscaloosa
    """
    st = (state or "").strip().upper() or None
    name = (city or "").strip()
    if (st and len(st) != 2) or (name and not st):
        raise HTTPException(status_code=422, detail="Give a 2-letter state, with or without a city")
    with tracer.start_as_current_span("local_events.list") as span:
        span.set_attribute("local_events.state", st or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await conn.fetchrow(PLACE_BY_NAME_SQL, st, name) if name else None
                if name and place is None:
                    return LocalEvents()
                return await _read(
                    conn, jurisdiction_id=place["jurisdiction_id"] if place else None,
                    state=None if place else st, kind=kind, limit=limit,
                )  # fmt: skip
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("local_events.list failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load events") from None


@router.get("/places/{jurisdiction_id}/events", response_model=LocalEvents)
async def place_events(
    jurisdiction_id: str = Path(..., description="A jurisdiction_id, or a census geoid."),
    limit: int = Query(100, ge=1, le=200),
) -> LocalEvents:
    """
    One place's upcoming events, soonest first.

    Example:
        GET /api/places/tuscaloosa_0177256/events
    """
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    with tracer.start_as_current_span("local_events.place") as span:
        span.set_attribute("local_events.jurisdiction_id", jid or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await place_by_id(conn, jid)
                if place is None:
                    raise HTTPException(status_code=404, detail="No place matches")
                result = await _read(conn, jurisdiction_id=place["jurisdiction_id"], state=None, kind=None, limit=limit)
                is_empty = result.total == 0
                span.set_attribute("local_events.empty", is_empty)
                if is_empty:
                    recorded = await record_coverage_gap(conn, place)
                    span.set_attribute("local_events.coverage_gap_recorded", recorded)
                    logger.info(
                        "local_events.coverage_gap place={} state={} recorded={}",
                        place["jurisdiction_id"],
                        place.get("state_code"),
                        recorded,
                    )
                return result
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("local_events.place failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load events") from None
