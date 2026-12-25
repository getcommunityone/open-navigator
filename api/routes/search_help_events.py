"""Public help and events as ``/api/search`` types (#5252).

``public_help`` reads ``public.homeless_resource`` (shelters, food pantries, health centers, benefit offices) and
``events`` reads ``public.local_event`` (upcoming only, a repeating event once, as ``GET /api/events`` lists it).

Privacy: a shelter that keeps its location private (``location_withheld``) is found by its name, its services and its
city, and shown with its phone. Its address is never read, matched or returned here, and neither is the directory's free
text, which could name the street.

The list and its count are built from the same SQL, so the tab's number is the number of rows behind it.
"""

from __future__ import annotations

from typing import Any

from core_lib.text import normalize_place_name, place_name_sql
from loguru import logger

from api.content_safety import safe_sql
from api.routes import search_postgres
from api.routes.local_events import SERIES_KEY
from api.routes.search_postgres import (
    DateRange,
    SearchResult,
    date_range_where,
    normalize_state_input,
)

_HEADLINE = "'HighlightAll=true, StartSel=<mark>, StopSel=</mark>'"

# What a listing offers, in words: its kind and its service tags ("food pantry, families").
HELP_SERVICES = "replace(array_to_string(array_prepend(r.resource_type, array_remove(r.service_tags, r.resource_type)), ', '), '_', ' ')"
HELP_TEXT = f"(coalesce(r.name, '') || '. ' || {HELP_SERVICES})"
EVENT_TEXT = "(e.title || '. ' || e.host_name)"


class _Params:
    """Values for one statement; ``p(v)`` adds one and gives its placeholder."""

    def __init__(self) -> None:
        self.values: list[Any] = []

    def __call__(self, value: Any) -> str:
        self.values.append(value)
        return f"${len(self.values)}"


def _match(text: str, query: str | None, topic_tsquery: str | None, p: _Params) -> tuple[list[str], str | None]:
    """The WHERE clauses for the words and the topic, and the tsquery whose words are marked in the result."""
    where: list[str] = []
    marks: list[str] = []
    if query and query.strip():
        marks.append(f"plainto_tsquery('english', {p(query.strip())}::text)")
    if topic_tsquery:
        marks.append(f"to_tsquery('english', {p(topic_tsquery)}::text)")
    where.extend(f"to_tsvector('english', {text}) @@ {m}" for m in marks)
    return where, " || ".join(marks) or None


async def _county_towns(county_fips: str | None) -> list[str]:
    if not (county_fips and county_fips.strip()):
        return []
    return [n.lower() for n in await search_postgres.resolve_county_city_names(county_fips)]


def help_sql(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    *,
    jurisdiction_id: str | None = None,
    county_fips: str | None = None,
    topic_tsquery: str | None = None,
    limit: int = 20,
    offset: int = 0,
    count_only: bool = False,
) -> tuple[str, list[Any]]:
    """The help listings in scope, best match first; with no words, A to Z. ``count_only`` gives one row, ``n``."""
    p = _Params()
    where, marks = _match(HELP_TEXT, query, topic_tsquery, p)
    where.append(safe_sql("r.name"))
    st = normalize_state_input(state)
    if jurisdiction_id:
        j = p(jurisdiction_id)
        where.append(f"{j}::text IN (r.jurisdiction_id, r.county_jurisdiction_id, r.place_jurisdiction_id)")
    elif st:
        where.append(f"r.state_code = {p(st.upper())}")
    if county_fips and county_fips.strip():
        where.append(f"r.county_geoid = {p(county_fips.strip())}")
    elif city and city.strip() and not jurisdiction_id:
        name = f"{p(normalize_place_name(city.strip()))}::text"
        where.append("(" + " OR ".join(place_name_sql(c, name) for c in ("r.city", "r.place_name", "r.county_name")) + ")")
    scope = " AND ".join(where)
    if count_only:
        return f"SELECT count(*) AS n FROM homeless_resource r WHERE {scope}", p.values
    snippet = f"ts_headline('english', {HELP_TEXT}, {marks}, {_HEADLINE})" if marks else HELP_TEXT
    rank = f"ts_rank(to_tsvector('english', {HELP_TEXT}), {marks}) DESC, " if marks else ""
    return (
        f"""
        SELECT r.resource_id, r.name, r.resource_type, r.city, r.state_code, r.phone, r.website_url,
               coalesce(r.location_withheld, true) AS location_withheld,
               CASE WHEN r.location_withheld IS FALSE THEN r.address END AS address,
               r.jurisdiction_id, r.source, r.source_url, r.attribution, r.last_updated_at, {snippet} AS snippet
        FROM homeless_resource r
        WHERE {scope}
        ORDER BY {rank}lower(r.name), r.resource_id
        LIMIT {p(max(limit, 0))}::int OFFSET {p(max(offset, 0))}::int
        """,
        p.values,
    )


def help_result(r: Any) -> SearchResult:
    """One help listing. No page of ours holds a single listing, so ``url`` is empty and the card links its source."""
    withheld = r["location_withheld"] is not False
    place = ", ".join(x for x in (r["city"], r["state_code"]) if x)
    updated = r["last_updated_at"]
    return SearchResult(
        result_type="public_help",
        title=r["name"] or "",
        subtitle=" • ".join(x for x in (place, (r["resource_type"] or "").replace("_", " ")) if x),
        description=r["snippet"] or "",
        url=None,
        score=1.0,
        metadata={
            "resource_id": r["resource_id"],
            "phone": r["phone"],
            "website_url": r["website_url"],
            "location_withheld": withheld,
            "address": None if withheld else r["address"],
            "city": r["city"],
            "state_code": r["state_code"],
            "jurisdiction_id": r["jurisdiction_id"],
            "source": r["source"],
            "source_url": r["source_url"],
            "attribution": r["attribution"],
            "as_of": updated.date().isoformat() if updated else None,
        },
    )


def events_search_sql(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    *,
    jurisdiction_id: str | None = None,
    county_towns: list[str] | None = None,
    topic_tsquery: str | None = None,
    dates: DateRange | None = None,
    sort: str | None = None,
    limit: int = 20,
    offset: int = 0,
    count_only: bool = False,
) -> tuple[str, list[Any]]:
    """Upcoming events in scope; a repeating event once, on its next date. Best match first, else soonest first."""
    p = _Params()
    where, marks = _match(EVENT_TEXT, query, topic_tsquery, p)
    where += ["coalesce(e.event_end_date, e.event_date) >= current_date", safe_sql("e.title", "e.host_name")]
    st = normalize_state_input(state)
    if jurisdiction_id:
        where.append(f"e.jurisdiction_id = {p(jurisdiction_id)}")
    elif st:
        where.append(f"e.state_code = {p(st.upper())}")
    if county_towns is not None:
        where.append(f"lower(j.name) = ANY({p(county_towns)}::text[])")
    elif city and city.strip() and not jurisdiction_id:
        where.append(place_name_sql("j.name", f"{p(normalize_place_name(city.strip()))}::text"))
    if dates:
        # An event that runs for days is in the range when any of its days is.
        where += date_range_where("coalesce(e.event_end_date, e.event_date)", (dates[0], None), p.values)
        where += date_range_where("e.event_date", (None, dates[1]), p.values)
    rank = f"ts_rank(to_tsvector('english', {EVENT_TEXT}), {marks})" if marks else "0"
    snippet = f"ts_headline('english', {EVENT_TEXT}, {marks}, {_HEADLINE})" if marks else "e.title"
    first = f"""
        SELECT DISTINCT ON ({SERIES_KEY})
               e.local_event_id, e.host_kind, e.host_name, e.title, e.event_date, e.event_end_date, e.start_time,
               e.location, e.ticket_url, e.source_url, e.jurisdiction_id, j.name AS place_name, e.state_code,
               {rank} AS rank, {snippet} AS snippet
        FROM local_event e LEFT JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id
        WHERE {" AND ".join(where)}
        ORDER BY {SERIES_KEY}, e.event_date, e.start_time NULLS LAST, e.local_event_id
    """
    if count_only:
        return f"SELECT count(*) AS n FROM ({first}) x", p.values
    soonest = "event_date, start_time NULLS LAST"
    order = {"date_asc": soonest, "date_desc": "event_date DESC, start_time DESC NULLS LAST"}.get(sort or "", f"rank DESC, {soonest}")
    return (
        f"SELECT * FROM ({first}) x ORDER BY {order}, title, local_event_id "
        f"LIMIT {p(max(limit, 0))}::int OFFSET {p(max(offset, 0))}::int",
        p.values,
    )


def event_result(r: Any) -> SearchResult:
    """One event. Its host's page is the only page about it, so ``url`` is empty and the card links that page by name."""
    place = ", ".join(x for x in (r["place_name"], r["state_code"]) if x)
    return SearchResult(
        result_type="event",
        title=r["title"],
        subtitle=" • ".join(x for x in (r["host_name"], place) if x),
        description=r["snippet"] or "",
        url=None,
        score=1.0,
        metadata={
            "local_event_id": r["local_event_id"],
            "date": r["event_date"].isoformat(),
            "end_date": r["event_end_date"].isoformat() if r["event_end_date"] else None,
            "start_time": r["start_time"],
            "host": r["host_name"],
            "host_kind": r["host_kind"],
            "location": r["location"],
            "ticket_url": r["ticket_url"],
            "source_url": r["source_url"],
            "jurisdiction": r["place_name"],
            "jurisdiction_id": r["jurisdiction_id"],
            "state_code": r["state_code"],
        },
    )


async def _rows(sql: str, params: list[Any]) -> list[Any]:
    pool = await search_postgres.get_db_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(sql, *params)


async def _count(sql: str, params: list[Any]) -> int:
    pool = await search_postgres.get_db_pool()
    async with pool.acquire() as conn:
        return int(await conn.fetchval(sql, *params) or 0)


async def search_help_pg(query: str | None = None, state: str | None = None, **scope: Any) -> list[SearchResult]:
    rows = await _rows(*help_sql(query, state, **scope))
    logger.info(f"PostgreSQL public help search: {len(rows)} results")
    return [help_result(r) for r in rows]


async def count_help(query: str | None = None, state: str | None = None, **scope: Any) -> int:
    return await _count(*help_sql(query, state, count_only=True, **scope))


async def _event_scope(county_fips: str | None) -> dict[str, Any]:
    return {"county_towns": await _county_towns(county_fips)} if county_fips and county_fips.strip() else {}


async def search_events_listing_pg(
    query: str | None = None, state: str | None = None, *, county_fips: str | None = None, **scope: Any
) -> list[SearchResult]:
    rows = await _rows(*events_search_sql(query, state, **await _event_scope(county_fips), **scope))
    logger.info(f"PostgreSQL events search: {len(rows)} results")
    return [event_result(r) for r in rows]


async def count_events_listing(
    query: str | None = None, state: str | None = None, *, county_fips: str | None = None, **scope: Any
) -> int:
    return await _count(*events_search_sql(query, state, count_only=True, **await _event_scope(county_fips), **scope))
