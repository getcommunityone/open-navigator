"""Weekly editions (#3514): ``GET /api/editions``, ``GET /api/editions/{jurisdiction_id}/{week_start}`` and
``GET /api/editions/sample`` (#5489).

Our Town Weekly (#4213), one edition per government per week, read from the served dbt models ``weekly_edition`` and
``weekly_edition_item`` (#3511; design: web_docs/docs/development/weekly-edition-design.md). Every line is copied from a
record and links to it, through the same privacy filter as the record's own page (#5551); nothing here writes text or
fills a gap. A place with no editions answers 200 with an empty list
and a ``reason``; an unknown week answers 404 (CLAUDE.md, No Fabricated Data). ``week_start`` is always an ISO date
string. Projects 2 (the weekly email) and 3 (embeds) read these same routes.

The list and the edition routes take a ``jurisdiction_id`` or the census ``geoid`` the Places list links with (``0177256`` for
``tuscaloosa_0177256``, #3555) and answer the canonical ``jurisdiction_id``. The list names the place even when it has
no editions, so the place paper never shows a raw id.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/editions", tags=["editions"])
tracer = trace.get_tracer(__name__)

NO_EDITIONS_REASON = "no editions yet for this place"
NO_PLACE_REASON = "no place matches this state and city"
NO_SAMPLE_REASON = "no editions yet"
SECTIONS = ("decisions", "meetings", "topics", "next_week", "analysed_since")


class EditionSummary(BaseModel):
    week_start: str = Field(..., description="Monday of the edition's week, ISO date (yyyy-mm-dd).")
    week_end: str = Field(..., description="Sunday of the edition's week, ISO date.")
    meeting_count: int = Field(..., description="Recorded meetings that week.")
    decision_count: int = Field(..., description="Scored decisions found that week (all of them).")
    pending_analysis_count: int = Field(..., description="Recorded meetings that week with no analysis yet.")
    upcoming_count: int = Field(..., description="Items in 'Coming up next week'.")
    topic_count: int = Field(
        ..., description="Topics that came up that week, all of them; the edition lists only the 10 most-discussed (#3518)."
    )
    is_quiet: bool = Field(..., description="True when no meeting was recorded that week.")
    published_at: str = Field(
        ..., description="When the edition was published, ISO timestamp; for the live week, when it was last built."
    )
    is_live: bool = Field(
        False,
        description="True for the week in progress (#4584): its lines so far, rebuilt every run, never in the newsletter.",
    )


class EditionListResponse(BaseModel):
    jurisdiction_id: str | None = Field(None, description="The place; null when state and city matched none.")
    display_name: str | None = Field(None, description="The place and its state, e.g. 'Sherborn, Massachusetts'.")
    edition_kind: Literal["place", "county_rollup"] | None = Field(None, description="place, or county_rollup for a county.")
    editions: list[EditionSummary] = Field(..., description="Newest first; empty when the place has none.")
    reason: str | None = Field(None, description="Why `editions` is empty; null when it isn't.")


class EditionSampleResponse(BaseModel):
    jurisdiction_id: str | None = Field(None, description="The sample edition's place; null when we hold no edition.")
    display_name: str | None = Field(None, description="The place and its state, e.g. 'Sherborn, Massachusetts'.")
    week_start: str | None = Field(None, description="Monday of the sample edition's week, ISO date (yyyy-mm-dd).")
    week_end: str | None = Field(None, description="Sunday of that week, ISO date.")
    reason: str | None = Field(None, description="Why there is no sample; null when there is one.")


class EditionLine(WithDecisionSentence):
    weekly_edition_item_id: str
    rank_in_section: int
    from_jurisdiction_id: str = Field(..., description="The government the line is about (in a roll-up, a member place).")
    from_name: str | None = Field(None, description="That government's name and state, e.g. 'Northport, Alabama'.")
    title: str | None = Field(
        None, description="Copied from the source record; private names are shortened and home addresses removed (#5551)."
    )
    summary: str | None = Field(
        None, description="Copied from the source record, filtered the same way; may hold <mark> around matched words."
    )
    source_kind: Literal["decision", "meeting", "topic", "upcoming"]
    source_id: str
    source_url: str = Field(..., description="The recording or agenda link.")
    start_seconds: int | None = Field(None, description="Moment in the recording, when known.")
    occurred_on: str | None = Field(None, description="Meeting date, or the agenda item's date; ISO date.")
    body_name: str | None = None
    outcome: str | None = None
    votes_yes: int | None = None
    votes_no: int | None = None
    decision_count: int | None = Field(None, description="Meeting lines: decisions found; null while still being analysed.")
    meeting_count: int | None = Field(None, description="Topic lines: meetings that week it came up in.")
    start_time: str | None = Field(None, description="Upcoming lines: the posted start time; null when none was posted.")
    location: str | None = Field(None, description="Upcoming lines: the posted room or place; null when none was posted.")
    subject: str | None = Field(
        None, description="Decision lines: the broad subject our reading gave it, e.g. 'Zoning and Land Use'; picks its drawing."
    )
    # The government the line is about, for the privacy filter: its officials keep their names, and at a school board
    # every private name goes. Never served.
    state_code: str | None = Field(None, exclude=True)
    jurisdiction_name: str | None = Field(None, exclude=True)
    jurisdiction_type: str | None = Field(None, exclude=True)


class EditionSections(BaseModel):
    decisions: list[EditionLine] = Field(...)
    meetings: list[EditionLine] = Field(...)
    topics: list[EditionLine] = Field(...)
    next_week: list[EditionLine] = Field(...)
    analysed_since: list[EditionLine] = Field(...)


class EditionDetailResponse(EditionSummary):
    jurisdiction_id: str
    display_name: str
    edition_kind: Literal["place", "county_rollup"]
    previous_week_start: str | None = Field(
        None,
        description="The edition before this one, ISO date; null for the first. Not always the week before: before the "
        "launch week only weeks with a recorded meeting have an edition (#3518).",
    )
    next_week_start: str | None = Field(
        None, description="The edition after this one, ISO date; null for the latest. May skip weeks with no edition."
    )
    last_meeting_week_start: str | None = Field(
        None, description="Quiet weeks: the latest earlier edition with recorded meetings, ISO date; null when none."
    )
    sections: EditionSections


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def summary_from_row(row: Any) -> EditionSummary:
    week = row["week_start"]
    return EditionSummary(
        week_start=week.isoformat(),
        week_end=(week + timedelta(days=6)).isoformat(),
        meeting_count=row["meeting_count"],
        decision_count=row["decision_count"],
        pending_analysis_count=row["pending_analysis_count"],
        upcoming_count=row["upcoming_count"],
        topic_count=row["topic_count"],
        is_quiet=row["is_quiet"],
        published_at=row["published_at"].isoformat(),
        is_live=bool(row.get("is_live", False)),
    )


RESOLVE_SQL = (
    "SELECT j.jurisdiction_id FROM jurisdictions j "
    "WHERE j.state_code = $1 AND lower(j.name) = lower($2) "
    "AND j.jurisdiction_type IN ('city', 'town', 'school_district', 'county') "
    "AND EXISTS (SELECT 1 FROM weekly_edition e WHERE e.jurisdiction_id = j.jurisdiction_id) "
    "ORDER BY array_position(ARRAY['city', 'town', 'school_district', 'county'], j.jurisdiction_type::text), "
    "j.population DESC NULLS LAST, j.jurisdiction_id LIMIT 1"
)
"""A saved place (state and city name, as the header picker keeps it) to the one government with editions: a city
first, then a town, a school district, a county; the most populous on a tie."""

RESOLVE_ID_SQL = (
    "SELECT j.jurisdiction_id, concat_ws(', ', coalesce(j.display_name, j.name), j.state_name) AS display_name "
    "FROM jurisdictions j WHERE j.jurisdiction_id = $1 OR j.geoid = $1 "
    "ORDER BY (j.jurisdiction_id = $1) DESC, "
    "EXISTS (SELECT 1 FROM weekly_edition e WHERE e.jurisdiction_id = j.jurisdiction_id) DESC, "
    "array_position(ARRAY['city', 'town', 'county', 'school_district'], j.jurisdiction_type::text) NULLS LAST, "
    "j.population DESC NULLS LAST, j.jurisdiction_id LIMIT 1"
)
"""A path id to the one government it names (#3555): an exact jurisdiction_id first; else the census geoid the Places
list links with. A place's geoid can also be a school district's NCES id (0404720 is Avondale and Maricopa Unified),
so the government with editions wins, then a city, a town, a county, a school district; the most populous on a tie."""

HELD_MEETINGS_CTE = (
    "WITH held AS ("
    "SELECT date_trunc('week', i.occurred_on)::date AS week_start, "
    "COUNT(DISTINCT i.source_id)::int AS held_meetings, "
    "COUNT(DISTINCT i.source_id) FILTER (WHERE i.decision_count IS NULL)::int AS held_pending "
    "FROM weekly_edition_item i "
    "WHERE i.jurisdiction_id = $1 AND i.section IN ('meetings', 'analysed_since') "
    "AND i.source_kind = 'meeting' AND i.occurred_on IS NOT NULL "
    "GROUP BY 1"
    ") "
)
"""Meetings held in each ISO week from published lines, including late arrivals under ``analysed_since`` (#5338).
Published ``weekly_edition`` rows stay append-only; the API reconciles counts and ``is_quiet`` at read time so the
archive never says "no meetings" for a week whose meetings appear on a later edition."""

LIST_SQL = (
    HELD_MEETINGS_CTE
    + "SELECT e.week_start, e.edition_kind, e.display_name, "
    "GREATEST(e.meeting_count, COALESCE(h.held_meetings, 0)) AS meeting_count, "
    "e.decision_count, "
    "GREATEST(e.pending_analysis_count, COALESCE(h.held_pending, 0)) AS pending_analysis_count, "
    "e.upcoming_count, e.topic_count, "
    "(e.is_quiet AND COALESCE(h.held_meetings, 0) = 0) AS is_quiet, e.published_at "
    "FROM weekly_edition e "
    "LEFT JOIN held h ON h.week_start = e.week_start "
    "WHERE e.jurisdiction_id = $1 "
    "ORDER BY week_start DESC"
)

EDITION_SQL = (
    HELD_MEETINGS_CTE
    + "SELECT e.week_start, e.edition_kind, e.display_name, "
    "GREATEST(e.meeting_count, COALESCE(h.held_meetings, 0)) AS meeting_count, "
    "e.decision_count, "
    "GREATEST(e.pending_analysis_count, COALESCE(h.held_pending, 0)) AS pending_analysis_count, "
    "e.upcoming_count, e.topic_count, "
    "(e.is_quiet AND COALESCE(h.held_meetings, 0) = 0) AS is_quiet, e.published_at, "
    "(SELECT max(p.week_start) FROM weekly_edition p WHERE p.jurisdiction_id = e.jurisdiction_id "
    " AND p.week_start < e.week_start) AS previous_week_start, "
    "(SELECT min(n.week_start) FROM weekly_edition n WHERE n.jurisdiction_id = e.jurisdiction_id "
    " AND n.week_start > e.week_start) AS next_week_start, "
    "(SELECT max(m.week_start) FROM weekly_edition m "
    " LEFT JOIN held hm ON hm.week_start = m.week_start "
    " WHERE m.jurisdiction_id = e.jurisdiction_id "
    " AND m.week_start < e.week_start "
    " AND (NOT m.is_quiet OR COALESCE(hm.held_meetings, 0) > 0)) AS last_meeting_week_start "
    "FROM weekly_edition e "
    "LEFT JOIN held h ON h.week_start = e.week_start "
    "WHERE e.jurisdiction_id = $1 AND e.week_start = $2"
)

_BASE_LINES_SQL = (
    "SELECT i.weekly_edition_item_id, i.section, i.rank_in_section, i.from_jurisdiction_id, "
    "concat_ws(', ', coalesce(j.display_name, j.name), j.state_name) AS from_name, i.title, i.summary, i.source_kind, "
    "i.source_id, i.source_url, i.start_seconds, i.occurred_on, i.body_name, i.outcome, i.votes_yes, i.votes_no, "
    "i.decision_count, i.meeting_count, i.start_time, i.location, d.primary_theme AS subject, "
    "d.decision_statement, j.state_code, j.name AS jurisdiction_name, j.jurisdiction_type "
    "FROM weekly_edition_item i LEFT JOIN jurisdictions j ON j.jurisdiction_id = i.from_jurisdiction_id "
    "LEFT JOIN event_decision d ON i.source_kind = 'decision' AND d.event_decision_id = i.source_id "
    "WHERE i.jurisdiction_id = $1 AND i.week_start = $2"
)

LINES_SQL = (
    "WITH late AS ("
    "SELECT DISTINCT ON (i.source_id) "
    "i.weekly_edition_item_id, i.week_start, i.rank_in_section, i.from_jurisdiction_id, "
    "i.title, i.summary, i.source_kind, i.source_id, i.source_url, i.start_seconds, i.occurred_on, "
    "i.body_name, i.outcome, i.votes_yes, i.votes_no, i.decision_count, i.meeting_count "
    "FROM weekly_edition_item i "
    "WHERE i.jurisdiction_id = $1 AND i.week_start > $2 "
    "AND i.section = 'analysed_since' AND i.source_kind = 'meeting' "
    "AND i.occurred_on IS NOT NULL AND date_trunc('week', i.occurred_on)::date = $2 "
    "AND NOT EXISTS ("
    "SELECT 1 FROM weekly_edition_item m "
    "WHERE m.jurisdiction_id = $1 AND m.week_start = $2 "
    "AND m.section = 'meetings' AND m.source_kind = 'meeting' AND m.source_id = i.source_id"
    ") "
    "ORDER BY i.source_id, i.week_start DESC, i.rank_in_section"
    ") "
    + _BASE_LINES_SQL
    + " UNION ALL "
    "SELECT i.weekly_edition_item_id, 'meetings'::text AS section, "
    "(10000 + row_number() OVER (ORDER BY i.occurred_on, i.week_start, i.rank_in_section, i.source_id))::int "
    "AS rank_in_section, "
    "i.from_jurisdiction_id, "
    "concat_ws(', ', coalesce(j.display_name, j.name), j.state_name) AS from_name, "
    "i.title, i.summary, i.source_kind, i.source_id, i.source_url, i.start_seconds, i.occurred_on, "
    "i.body_name, i.outcome, i.votes_yes, i.votes_no, i.decision_count, i.meeting_count, "
    "NULL::text AS start_time, NULL::text AS location, NULL::text AS subject, "
    "NULL::text AS decision_statement, j.state_code, j.name AS jurisdiction_name, j.jurisdiction_type "
    "FROM late i LEFT JOIN jurisdictions j ON j.jurisdiction_id = i.from_jurisdiction_id "
    "ORDER BY section, rank_in_section"
)

LIVE_SUMMARY_SQL = (
    "WITH last AS (SELECT max(week_start) AS week_start, (array_agg(edition_kind ORDER BY week_start DESC))[1] AS "
    "edition_kind, (array_agg(display_name ORDER BY week_start DESC))[1] AS display_name FROM weekly_edition "
    "WHERE jurisdiction_id = $1) "
    "SELECT i.week_start, last.edition_kind, last.display_name, "
    "count(*) FILTER (WHERE i.section = 'meetings')::int AS meeting_count, "
    "count(*) FILTER (WHERE i.section = 'decisions')::int AS decision_count, "
    "count(*) FILTER (WHERE i.section = 'meetings' AND i.decision_count IS NULL)::int AS pending_analysis_count, "
    "count(*) FILTER (WHERE i.section = 'next_week')::int AS upcoming_count, "
    "count(*) FILTER (WHERE i.section = 'topics')::int AS topic_count, "
    "(count(*) FILTER (WHERE i.section = 'meetings') = 0) AS is_quiet, max(i.built_at) AS published_at, "
    "last.week_start AS previous_week_start, TRUE AS is_live "
    "FROM weekly_edition_live_item i CROSS JOIN last "
    "WHERE i.jurisdiction_id = $1 AND i.week_start > last.week_start AND ($2::date IS NULL OR i.week_start = $2) "
    "GROUP BY i.week_start, last.edition_kind, last.display_name, last.week_start ORDER BY i.week_start DESC"
)
"""The week in progress (#4584), counted from its lines so far: only weeks after the place's last published edition.
Its counts are of the lines listed (decisions at most 10 per government, topics at most 10), not of every record."""

LIVE_LINES_SQL = (
    _BASE_LINES_SQL
    .replace("i.weekly_edition_item_id,", "i.weekly_edition_live_item_id AS weekly_edition_item_id,")
    .replace("FROM weekly_edition_item i", "FROM weekly_edition_live_item i")
    + " ORDER BY i.section, i.rank_in_section"
)

# Fallback when weekly_edition_item / weekly_edition_live_item lacks start_time/location columns (#4765).
LINES_LEGACY_SQL = LINES_SQL.replace("i.start_time, i.location,", "NULL::text AS start_time, NULL::text AS location,")
LIVE_LINES_LEGACY_SQL = LIVE_LINES_SQL.replace(
    "i.start_time, i.location,", "NULL::text AS start_time, NULL::text AS location,"
)


LIST_NO_ITEMS_SQL = (
    "SELECT week_start, edition_kind, display_name, meeting_count, decision_count, pending_analysis_count, "
    "upcoming_count, topic_count, is_quiet, published_at FROM weekly_edition WHERE jurisdiction_id = $1 "
    "ORDER BY week_start DESC"
)

EDITION_NO_ITEMS_SQL = (
    "SELECT e.week_start, e.edition_kind, e.display_name, e.meeting_count, e.decision_count, e.pending_analysis_count, "
    "e.upcoming_count, e.topic_count, e.is_quiet, e.published_at, "
    "(SELECT max(p.week_start) FROM weekly_edition p WHERE p.jurisdiction_id = e.jurisdiction_id "
    " AND p.week_start < e.week_start) AS previous_week_start, "
    "(SELECT min(n.week_start) FROM weekly_edition n WHERE n.jurisdiction_id = e.jurisdiction_id "
    " AND n.week_start > e.week_start) AS next_week_start, "
    "(SELECT max(m.week_start) FROM weekly_edition m WHERE m.jurisdiction_id = e.jurisdiction_id "
    " AND m.week_start < e.week_start AND NOT m.is_quiet) AS last_meeting_week_start "
    "FROM weekly_edition e WHERE e.jurisdiction_id = $1 AND e.week_start = $2"
)

# One real edition for a reader who hasn't chosen a place (#5489). Among city and town editions of the four newest
# weeks that recorded a meeting: the most decisions, then the newer week, then the most meetings, then the place id.
# A school district's edition has kind 'place' too; it is left out, because the link sits beside "Get your town's
# weekly email". The counts only order the rows; they aren't served, because the edition's own page counts late
# meetings too (LIST_SQL).
SAMPLE_SQL = (
    "SELECT e.jurisdiction_id, e.display_name, e.week_start "
    "FROM weekly_edition e JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id "
    "WHERE e.edition_kind = 'place' AND j.jurisdiction_type IN ('city', 'town') AND NOT e.is_quiet "
    "AND e.week_start >= (SELECT max(w.week_start) FROM weekly_edition w WHERE w.edition_kind = 'place') - 21 "
    "ORDER BY e.decision_count DESC, e.week_start DESC, e.meeting_count DESC, e.jurisdiction_id "
    "LIMIT 1"
)


async def fetch_edition_list(conn: Any, jurisdiction_id: str) -> list[Any]:
    """Read a place's edition summaries, falling back if ``weekly_edition_item`` isn't built yet (#5338)."""
    try:
        return list(await conn.fetch(LIST_SQL, jurisdiction_id))
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("editions: retrying list without late-meeting reconciliation ({})", e)
        return list(await conn.fetch(LIST_NO_ITEMS_SQL, jurisdiction_id))


async def fetch_edition_row(conn: Any, jurisdiction_id: str, week_start: date) -> Any:
    """Read one edition summary, falling back if ``weekly_edition_item`` isn't built yet (#5338)."""
    try:
        return await conn.fetchrow(EDITION_SQL, jurisdiction_id, week_start)
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("editions: retrying edition without late-meeting reconciliation ({})", e)
        return await conn.fetchrow(EDITION_NO_ITEMS_SQL, jurisdiction_id, week_start)


async def fetch_edition_lines(
    conn: Any,
    jurisdiction_id: str,
    week_start: date,
    *,
    live: bool = False,
) -> list[Any]:
    """Read an edition's lines, falling back when start_time/location aren't published yet (#4765)."""
    primary = LIVE_LINES_SQL if live else LINES_SQL
    fallback = LIVE_LINES_LEGACY_SQL if live else LINES_LEGACY_SQL
    try:
        return list(await conn.fetch(primary, jurisdiction_id, week_start))
    except asyncpg.exceptions.UndefinedColumnError as e:
        logger.warning("editions: retrying without start_time/location ({})", e)
        return list(await conn.fetch(fallback, jurisdiction_id, week_start))


async def live_summaries(conn: Any, jurisdiction_id: str, week_start: date | None = None) -> list[Any]:
    """The live week's summary rows; none when the live table isn't built yet."""
    try:
        return list(await conn.fetch(LIVE_SUMMARY_SQL, jurisdiction_id, week_start))
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("editions: weekly_edition_live_item isn't here yet ({})", e)
        return []


async def resolve_place(conn: Any, place_id: str) -> tuple[str, str | None]:
    """The canonical jurisdiction_id and display name for a jurisdiction_id or geoid; the id itself when none matches."""
    row = await conn.fetchrow(RESOLVE_ID_SQL, place_id)
    if row is None:
        return place_id, None
    return row["jurisdiction_id"], row["display_name"]


def sections_from_rows(rows: list[Any]) -> EditionSections:
    grouped: dict[str, list[EditionLine]] = {s: [] for s in SECTIONS}
    for r in rows:
        if r["section"] not in grouped:
            continue
        data = {k: r[k] for k in r.keys() if k != "section"}  # noqa: SIM118 (an asyncpg Record iterates its values)
        data["occurred_on"] = _iso(data.get("occurred_on"))
        grouped[r["section"]].append(EditionLine(**data))
    return EditionSections(**grouped)


@router.get("", response_model=EditionListResponse)
async def list_editions(
    jurisdiction_id: str | None = Query(None, description="The place's jurisdiction_id, or its census geoid."),
    state: str | None = Query(None, description="2-letter state code, with city, when jurisdiction_id is not known."),
    city: str | None = Query(None, description="Place name within the state (the header's saved place)."),
    include_live: bool = Query(
        False,
        description="Also list the week in progress first, with is_live true (#4584). The website asks for it; the "
        "weekly email doesn't, so the newsletter only ever has published editions.",
    ),
) -> EditionListResponse:
    """
    A place's weekly editions, newest first, with each week's counts. No editions: 200, an empty list and a reason.

    Example:
        GET /api/editions?jurisdiction_id=sherborn_2501761380
    """
    jid = (jurisdiction_id or "").strip()
    st = (state or "").strip().upper()
    name = (city or "").strip()
    place_name: str | None = None
    if not jid and not (len(st) == 2 and name):
        raise HTTPException(status_code=422, detail="Give jurisdiction_id, or state and city")
    with tracer.start_as_current_span("editions.list") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if jid:
                    jid, place_name = await resolve_place(conn, jid)
                else:
                    jid = await conn.fetchval(RESOLVE_SQL, st, name) or ""
                    if not jid:
                        return EditionListResponse(editions=[], reason=NO_PLACE_REASON)
                span.set_attribute("editions.jurisdiction_id", jid)
                rows = await fetch_edition_list(conn, jid)
                live = await live_summaries(conn, jid) if include_live and rows else []
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("editions: weekly_edition isn't here yet ({})", e)
            return EditionListResponse(
                jurisdiction_id=jid or None, display_name=place_name, editions=[], reason=NO_EDITIONS_REASON
            )
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("editions list error ({}): {}", jid, e)
            raise HTTPException(status_code=500, detail="Failed to load editions")
    if not rows:
        return EditionListResponse(
            jurisdiction_id=jid, display_name=place_name, editions=[], reason=NO_EDITIONS_REASON
        )
    return EditionListResponse(
        jurisdiction_id=jid,
        display_name=rows[0]["display_name"],
        edition_kind=rows[0]["edition_kind"],
        editions=[summary_from_row(r) for r in [*live, *rows]],
    )


@router.get("/sample", response_model=EditionSampleResponse)
async def sample_edition() -> EditionSampleResponse:
    """
    One real, published edition, for a reader who hasn't chosen a place (#5489). It names the place and the week, so
    the site can link to that edition's own page. The pick is a fixed rule, not a recommendation: among city and town
    editions of the four newest weeks that recorded a meeting, the one with the most decisions; a tie goes to the
    newer week, then the most meetings, then the place id. No edition at all: 200 with null fields and a ``reason``.

    Example:
        GET /api/editions/sample
    """
    with tracer.start_as_current_span("editions.sample") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(SAMPLE_SQL)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("editions: weekly_edition isn't here yet ({})", e)
            return EditionSampleResponse(reason=NO_SAMPLE_REASON)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("editions sample error: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load the sample edition")
        if row is None:
            return EditionSampleResponse(reason=NO_SAMPLE_REASON)
        span.set_attribute("editions.jurisdiction_id", row["jurisdiction_id"])
    week = row["week_start"]
    return EditionSampleResponse(
        jurisdiction_id=row["jurisdiction_id"],
        display_name=row["display_name"],
        week_start=week.isoformat(),
        week_end=(week + timedelta(days=6)).isoformat(),
    )


@router.get("/{jurisdiction_id}/{week_start}", response_model=EditionDetailResponse)
async def get_edition(
    jurisdiction_id: Annotated[str, Path(description="The place's jurisdiction_id, or its census geoid.")],
    week_start: Annotated[date, Path(description="Monday of the week, ISO date (yyyy-mm-dd).")],
) -> EditionDetailResponse:
    """
    One edition: its header counts, previous and next editions, and its lines grouped by section. Unknown week: 404.

    Example:
        GET /api/editions/sherborn_2501761380/2026-11-30
    """
    with tracer.start_as_current_span("editions.get") as span:
        span.set_attribute("editions.jurisdiction_id", jurisdiction_id)
        span.set_attribute("editions.week_start", week_start.isoformat())
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                jurisdiction_id, _ = await resolve_place(conn, jurisdiction_id)
                span.set_attribute("editions.jurisdiction_id", jurisdiction_id)
                row = await fetch_edition_row(conn, jurisdiction_id, week_start)
                lines = await fetch_edition_lines(conn, jurisdiction_id, week_start) if row else []
                if row is None:
                    # #4584: the week in progress, from its lines so far.
                    live = await live_summaries(conn, jurisdiction_id, week_start)
                    row = live[0] if live else None
                    lines = await fetch_edition_lines(conn, jurisdiction_id, week_start, live=True) if row else []
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("editions: weekly_edition isn't here yet ({})", e)
            raise HTTPException(status_code=404, detail="No edition for this place and week")
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("edition error ({} {}): {}", jurisdiction_id, week_start, e)
            raise HTTPException(status_code=500, detail="Failed to load the edition")
    if row is None:
        raise HTTPException(status_code=404, detail="No edition for this place and week")
    summary = summary_from_row(row)
    detail = EditionDetailResponse(
        **summary.model_dump(),
        jurisdiction_id=jurisdiction_id,
        display_name=row["display_name"],
        edition_kind=row["edition_kind"],
        previous_week_start=_iso(row["previous_week_start"]),
        next_week_start=_iso(row.get("next_week_start")),
        last_meeting_week_start=_iso(row.get("last_meeting_week_start")) if row["is_quiet"] else None,
        sections=sections_from_rows(lines),
    )
    return await redact_response(detail, SNIPPET_FIELDS)
