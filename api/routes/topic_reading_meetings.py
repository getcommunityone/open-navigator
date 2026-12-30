"""``GET /api/topics/{topic}/meetings-by-reading`` (#1292): the meetings behind one bar of a topic story's "Who spoke"
breakdown (``TopicPositionsBreakdown``), so the bar's number opens its list and the list adds up to it.

``reading`` is one of the four bars: ``against``, ``for``, ``split`` or ``silent``. The scope (``state``, ``city``), the
``side`` and the ``proposition`` are read exactly as ``GET /api/topics/{topic}/caption-facts`` reads them, and each
reading is the same SQL fragment its ``public_<reading>_meetings`` count uses (``build_lean_sql`` /
``build_v4_lean_sql`` in ``topic_caption_facts.py``). So ``total`` is that count, one row per meeting (``video_id``):

* a topic with v4 proposition readings filters ``v4_stance`` on the chosen side's stance column for the chosen
  proposition (the default proposition is the same ``resolve_proposition`` choice), only meetings in a state;
* any other topic filters ``topic_meeting_lean`` (``data_center_meeting_lean`` for data centers) with the v1 fragments,
  leaving out keyword false hits (``excluded_no_item``), only meetings in a state.

Each row is the meeting's place and date, and its title where the record has one. Newest meeting first. Nothing is
estimated: a missing title or date is null. Counting a bar is not a trend (CLAUDE.md, Trends Are Shares).

The lean marts hold no title. It comes from ``topic_transcript_link`` (``meeting_title_sql``), which every meeting tagged
with a topic has a row in, and a person's name in one is shortened as everywhere else (#5585). A recording posted long
after its meeting is listed with the day in its title (``meeting_day``, #5597).
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

import asyncpg
from core_lib.text import normalize_place_name, place_name_sql
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api import topic_readings as readings
from api.meeting_title_date import meeting_day
from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_caption_facts import (
    DATA_CENTERS_TOPIC_ID,
    LEAN_COUNTED_SQL,
    PUBLIC_FOR_SQL,
    PUBLIC_SILENT_SQL,
    PUBLIC_SPLIT_SQL,
    RESOLVE_SQL,
    TOPIC_ALIASES,
)
from api.topic_readings import TopicSide

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

Reading = Literal["against", "for", "split", "silent"]
MAX_LIMIT = 100

# The v1 fragment each caption-facts count uses (``build_lean_sql``), keyed by the bar it draws.
V1_READING_SQL: dict[str, str] = {
    "against": "l.public_against",
    "for": PUBLIC_FOR_SQL,
    "split": PUBLIC_SPLIT_SQL,
    "silent": PUBLIC_SILENT_SQL,
}


def meeting_title_sql(video_id: str) -> str:
    """The recording's title for a column holding a video id, or null. One recording has one title, whichever topic's
    row it is read from."""
    return (
        "(SELECT x.event_title FROM topic_transcript_link x "
        f"WHERE x.video_id = {video_id} AND x.event_title IS NOT NULL ORDER BY x.event_title LIMIT 1)"
    )


class ReadingMeeting(BaseModel):
    video_id: str
    title: str | None = None
    date: str | None = Field(None, description="ISO date of the meeting, when on record.")
    jurisdiction_name: str | None = None
    state_code: str | None = None


class ReadingMeetingList(BaseModel):
    topic_id: int | None = None
    reading: Reading
    reading_source: Literal["v4", "v1"] = Field(..., description="v4 proposition readings, or the v1 lean mart.")
    proposition: str | None = Field(None, description="The proposition read (v4 only), as caption-facts chose it.")
    side: TopicSide = TopicSide.public
    state_code: str | None = None
    city: str | None = None
    total: int = Field(0, description="Meetings with this reading in scope: caption-facts' public_<reading>_meetings.")
    items: list[ReadingMeeting] = Field(default_factory=list)


def _scope(alias: str, params: list[Any], state_code: str | None, city_like: str | None) -> list[str]:
    where = [f"{alias}.state_code IS NOT NULL"]
    if state_code:
        params.append(state_code)
        where.append(f"{alias}.state_code = ${len(params)}")
    if city_like:
        params.append(city_like)
        where.append(place_name_sql(f"{alias}.jurisdiction_name", f"${len(params)}"))
    return where


def build_v1_sql(
    topic_id: int, reading: str, state_code: str | None, city_like: str | None, limit: int, offset: int
) -> tuple[str, str, list[Any]]:
    """(list SQL, count SQL, params) over the v1 lean mart. The list takes two more params: limit, offset."""
    params: list[Any] = []
    where = _scope("l", params, state_code, city_like)
    where.append(LEAN_COUNTED_SQL)
    where.append(f"({V1_READING_SQL[reading]})")
    if topic_id == DATA_CENTERS_TOPIC_ID:
        table = "data_center_meeting_lean"
    else:
        params.append(topic_id)
        where.append(f"l.topic_id = ${len(params)}")
        table = "topic_meeting_lean"
    where_sql = " AND ".join(where)
    count_sql = f"SELECT count(*)::int FROM {table} l WHERE {where_sql}"
    n = len(params)
    list_sql = (
        f"SELECT l.video_id, {meeting_title_sql('l.video_id')} AS title, l.meeting_date, l.jurisdiction_name, l.state_code "
        f"FROM {table} l WHERE {where_sql} "
        f"ORDER BY l.meeting_date DESC NULLS LAST, l.video_id LIMIT ${n + 1} OFFSET ${n + 2}"
    )
    return list_sql, count_sql, params + [limit, offset]


def build_v4_sql(
    topic_id: int,
    reading: str,
    side: TopicSide,
    proposition: str,
    state_code: str | None,
    city_like: str | None,
    limit: int,
    offset: int,
) -> tuple[str, str, list[Any]]:
    """(list SQL, count SQL, params) over ``v4_stance``, as ``build_v4_lean_sql`` counts it. $1 topic, $2 proposition."""
    params: list[Any] = [topic_id, proposition]
    where = _scope("s", params, state_code, city_like)
    params.append(reading)
    where.append(f"{readings.SIDE_STANCE_COLUMN[side]} = ${len(params)}")
    ctes = f"WITH {readings.v4_stance_ctes(TopicSide.all, '$2')}"
    where_sql = " AND ".join(where)
    count_sql = f"{ctes} SELECT count(*)::int FROM v4_stance s WHERE {where_sql}"
    n = len(params)
    list_sql = (
        f"{ctes} SELECT s.video_id, {meeting_title_sql('s.video_id')} AS title, m.meeting_date, "
        "s.jurisdiction_name, s.state_code "
        "FROM v4_stance s "
        "LEFT JOIN LATERAL ("
        "SELECT max(r.meeting_date) AS meeting_date "
        "FROM proposition_meeting_reading r WHERE r.video_id = s.video_id AND r.topic_id = $1"
        ") m ON TRUE "
        f"WHERE {where_sql} "
        f"ORDER BY m.meeting_date DESC NULLS LAST, s.video_id LIMIT ${n + 1} OFFSET ${n + 2}"
    )
    return list_sql, count_sql, params + [limit, offset]


def to_item(r: Any) -> ReadingMeeting:
    video_id = str(r["video_id"])
    d = r["meeting_date"]
    if isinstance(d, dt.date):
        d = meeting_day(d, r["title"], video_id)
    return ReadingMeeting(
        video_id=video_id,
        title=r["title"],
        date=d.isoformat() if hasattr(d, "isoformat") else (str(d) if d else None),
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
    )


@router.get("/{topic}/meetings-by-reading", response_model=ReadingMeetingList)
async def topic_meetings_by_reading(
    topic: str = Path(..., description="Topic query slug (e.g. short-term-rentals) or topic id."),
    reading: Reading = Query(..., description="The bar: against, for, split or silent."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, description="Optional city (with a state); case-insensitive name match."),
    side: TopicSide = Query(TopicSide.public, description="As caption-facts: whose position (v4 topics only)."),
    proposition: str | None = Query(None, description="As caption-facts: the proposition read (v4 topics only)."),
    limit: int = Query(25, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
) -> ReadingMeetingList:
    """One row per meeting behind a "Who spoke" bar; ``total`` equals caption-facts' count for the same scope."""
    slug = TOPIC_ALIASES.get(topic.strip().lower(), topic.strip().lower())
    state_code = state.strip().upper() if state and state.strip() else None
    city_clean = city.strip() if city and city.strip() and state_code else None
    city_like = (normalize_place_name(city_clean) or None) if city_clean else None
    with tracer.start_as_current_span("topics.meetings-by-reading") as span:
        span.set_attribute("reading.topic", slug)
        span.set_attribute("reading.reading", reading)
        span.set_attribute("reading.state", state_code or "")
        span.set_attribute("reading.city", city_clean or "")
        span.set_attribute("reading.side", side.value)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                found = await conn.fetch(RESOLVE_SQL, slug)
                if not found:
                    raise HTTPException(status_code=404, detail="No such topic.")
                topic_id = int(found[0]["topic_id"])
                choice = await readings.resolve_proposition(
                    conn, topic_id, proposition, state_code=state_code, city_like=city_like
                )
                if choice is not None:
                    list_sql, count_sql, params = build_v4_sql(
                        topic_id, reading, side, choice.slug, state_code, city_like, limit, offset
                    )
                else:
                    list_sql, count_sql, params = build_v1_sql(topic_id, reading, state_code, city_like, limit, offset)
                span.set_attribute("reading.source", "v4" if choice else "v1")
                span.set_attribute("reading.proposition", choice.slug if choice else "")
                total = await conn.fetchval(count_sql, *params[:-2])
                rows = await conn.fetch(list_sql, *params)
        except HTTPException:
            raise
        except asyncpg.exceptions.UndefinedTableError as e:
            # Not published here yet: an empty list with total 0, as caption-facts reads the lean counts as missing.
            logger.warning("meetings-by-reading: relation not published yet ({})", e)
            empty = ReadingMeetingList(
                reading=reading, reading_source="v1", side=side, state_code=state_code, city=city_clean
            )
            return await redact_response(empty, SNIPPET_FIELDS)
        except Exception as exc:
            logger.exception("meetings-by-reading failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Meetings by reading are unavailable right now.") from exc
        listed = ReadingMeetingList(
            topic_id=topic_id,
            reading=reading,
            reading_source="v4" if choice else "v1",
            proposition=choice.slug if choice else None,
            side=side,
            state_code=state_code,
            city=city_clean,
            total=int(total or 0),
            items=[to_item(r) for r in rows],
        )
        return await redact_response(listed, SNIPPET_FIELDS)
