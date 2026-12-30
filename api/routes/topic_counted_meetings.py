"""``GET /api/topics/{topic}/counted-meetings`` (#1292): the meetings behind a topic's meeting count, so the story
Overview's meetings tile opens its list and the list adds up to it.

The tile reads ``caption-facts``' ``meetings``, which for the nation and a state is ``sum(topic_meeting_year.meetings)``
over rows with a state (``_fetch_topic_state_counts``). ``topic_meeting`` holds those meetings one row per topic and
meeting, and ``topic_meeting_year`` aggregates it, so ``total`` here is that number:

* ``state`` narrows to one state; without it, every meeting with a state (the nation is the states' sum).
* A city scope is not served: the city count comes from other sources (``topic_place_meeting``, the data center
  mentions), so a list could not promise to add up to it. The tile stays plain there.
* ``jurisdiction_ids`` (#5597) narrows a state to those governments, for a county open on the explorer's map. The names in
  ``topic_meeting`` are matched to governments the way ``/api/topics/{id}/places`` matches them for ``recorded_places``,
  so ``total`` is the sum of the ``meetings`` those rows carry: the number the map colours the county by.

Each row is the meeting's place and date, newest first, with its title where ``topic_transcript_link`` holds one
(``meeting_title_sql``, #5585), and the verbatim passage that matched, from the same table (#5597), so a list can show why
each meeting is in it. Nothing is estimated: a missing title or passage is null. A title with unsafe words, or one naming a
student event, is left out with its passage, and so is a passage with unsafe words: the meeting still counts, so the list
keeps adding up. Until ``topic_meeting`` is published the route answers ``available: false`` and no rows, never a stand-in
total. A count of meetings is a size, not a trend (CLAUDE.md, Trends Are Shares).
"""

from __future__ import annotations

from typing import Any

import asyncpg
from core_lib.privacy.student_passages import is_student_event_title
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe, is_unsafe_speech
from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.routes.jurisdiction_match import fetch_matched_places, jurisdiction_match_ctes
from api.routes.search_postgres import get_db_pool
from api.routes.topic_caption_facts import RESOLVE_SQL, TOPIC_ALIASES
from api.routes.topic_reading_meetings import ReadingMeeting, meeting_title_sql, to_item

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

MAX_LIMIT = 100
# More governments than any county has. Past it the request is refused: a cut list would give a wrong total.
MAX_PLACE_IDS = 300

# $1 topic id, $2 state or null. Only meetings with a state: the nation's count is the states' sum.
_WHERE = "m.topic_id = $1 AND m.state_code IS NOT NULL AND ($2::text IS NULL OR m.state_code = $2::text)"
COUNT_SQL = f"SELECT count(*)::int FROM topic_meeting m WHERE {_WHERE}"
# The recording's one row for this topic: the passage that matched, and its second.
_LINK = "FROM topic_transcript_link l WHERE l.topic_id = m.topic_id AND l.video_id = m.video_id LIMIT 1"
# $3 limit, $4 offset.
LIST_SQL = f"""
    SELECT m.video_id, {meeting_title_sql("m.video_id")} AS title, m.meeting_date, m.jurisdiction_name, m.state_code,
           (SELECT l.evidence_passage {_LINK}) AS excerpt, (SELECT l.start_seconds {_LINK}) AS start_seconds
    FROM topic_meeting m
    WHERE {_WHERE}
    ORDER BY m.meeting_date DESC, m.video_id
    LIMIT $3 OFFSET $4
"""
# The same list without titles or passages, for a serving copy without topic_transcript_link.
LIST_NO_TITLE_SQL = f"""
    SELECT m.video_id, NULL::text AS title, m.meeting_date, m.jurisdiction_name, m.state_code,
           NULL::text AS excerpt, NULL::numeric AS start_seconds
    FROM topic_meeting m
    WHERE {_WHERE}
    ORDER BY m.meeting_date DESC, m.video_id
    LIMIT $3 OFFSET $4
"""


def _place_names_sql(prefer_topic: bool) -> str:
    """The names ``topic_meeting`` files the governments in $3 under. $1 topic id, $2 state."""
    return (
        """
    WITH all_name AS (
        SELECT DISTINCT m.jurisdiction_name FROM topic_meeting m
        WHERE m.topic_id = $1 AND m.state_code = $2 AND btrim(m.jurisdiction_name) <> ''
    ),"""
        + jurisdiction_match_ctes(state_sql="$2", topic_sql="$1" if prefer_topic else None)
        + """
    SELECT g.jurisdiction_name FROM matched g WHERE g.jurisdiction_id = ANY($3::text[])
"""
    )


# The same three reads for some of a state's governments: their names follow the parameters above.
_IN_PLACES = "m.jurisdiction_name = ANY(${n}::text[])"
PLACES_COUNT_SQL = f"{COUNT_SQL} AND {_IN_PLACES.format(n=3)}"
PLACES_LIST_SQL = LIST_SQL.replace(_WHERE, f"{_WHERE} AND {_IN_PLACES.format(n=5)}")
PLACES_LIST_NO_TITLE_SQL = LIST_NO_TITLE_SQL.replace(_WHERE, f"{_WHERE} AND {_IN_PLACES.format(n=5)}")


class CountedMeeting(ReadingMeeting):
    excerpt: str | None = Field(
        None, description="Verbatim passage that matched the topic, matched words wrapped in <mark>. Null when we hold none."
    )
    start_seconds: float | None = Field(None, description="Where the passage starts in the recording.")
    # The privacy filter reads this to know a school board's meeting by its title. Never served.
    event_title: str | None = Field(None, exclude=True)


class CountedMeetingList(BaseModel):
    available: bool = Field(False, description="False until public.topic_meeting is published.")
    topic_id: int | None = None
    state_code: str | None = None
    total: int | None = Field(
        None,
        description="Meetings in scope: caption-facts' meetings for the nation or the state, or the sum of the named "
        "governments' `recorded_places` meetings. Null when unavailable.",
    )
    items: list[CountedMeeting] = Field(default_factory=list)


async def _rows(conn: Any, params: list[Any], names: list[str] | None) -> list[Any]:
    with_title, no_title = (LIST_SQL, LIST_NO_TITLE_SQL) if names is None else (PLACES_LIST_SQL, PLACES_LIST_NO_TITLE_SQL)
    args = params if names is None else [*params, names]
    try:
        return list(await conn.fetch(with_title, *args))
    except asyncpg.exceptions.UndefinedTableError as e:
        if "topic_transcript_link" not in str(e):
            raise
        logger.warning("counted-meetings: topic_transcript_link not published ({}); no titles", e)
        return list(await conn.fetch(no_title, *args))


def _item(row: Any) -> CountedMeeting:
    title, excerpt, start = row["title"], row["excerpt"], row["start_seconds"]
    item = CountedMeeting(**to_item(row).model_dump(), event_title=title)
    if is_unsafe(title) or is_student_event_title(title):
        item.title = None
    elif excerpt and not is_unsafe_speech(excerpt):
        item.excerpt = excerpt
        item.start_seconds = float(start) if start is not None else None
    return item


def _place_ids(jurisdiction_ids: str | None, state_code: str | None) -> list[str] | None:
    """The governments asked for, each once; None for the whole nation or state."""
    if jurisdiction_ids is None:
        return None
    if state_code is None:
        raise HTTPException(status_code=422, detail="jurisdiction_ids needs a state.")
    ids = list(dict.fromkeys(i.strip() for i in jurisdiction_ids.split(",") if i.strip()))
    if len(ids) > MAX_PLACE_IDS:
        raise HTTPException(status_code=422, detail=f"At most {MAX_PLACE_IDS} jurisdiction_ids.")
    return ids


@router.get("/{topic}/counted-meetings", response_model=CountedMeetingList)
async def topic_counted_meetings(
    topic: str = Path(..., description="Topic query slug (e.g. data-centers) or topic id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    jurisdiction_ids: str | None = Query(
        None,
        description=f"Optional, with `state`: comma-separated jurisdiction_ids (a county's `recorded_places` rows from "
        f"/api/topics/{{id}}/places), at most {MAX_PLACE_IDS}. `total` is then the sum of their `meetings`.",
    ),
    limit: int = Query(25, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
) -> CountedMeetingList:
    """One row per meeting behind a topic's meeting count; ``total`` equals caption-facts' ``meetings``, or, for named
    governments, the meetings the map counts for them."""
    slug = TOPIC_ALIASES.get(topic.strip().lower(), topic.strip().lower())
    state_code = state.strip().upper() if state and state.strip() else None
    ids = _place_ids(jurisdiction_ids, state_code)
    with tracer.start_as_current_span("topics.counted-meetings") as span:
        span.set_attribute("counted.topic", slug)
        span.set_attribute("counted.state", state_code or "")
        span.set_attribute("counted.place_ids", len(ids or []))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                found = await conn.fetch(RESOLVE_SQL, slug)
                if not found:
                    raise HTTPException(status_code=404, detail="No such topic.")
                topic_id = int(found[0]["topic_id"])
                names = None
                if ids is not None:
                    found_names = await fetch_matched_places(
                        conn, _place_names_sql(True), _place_names_sql(False), topic_id, state_code, ids
                    )
                    names = [str(r["jurisdiction_name"]) for r in found_names]
                    total = await conn.fetchval(PLACES_COUNT_SQL, topic_id, state_code, names)
                else:
                    total = await conn.fetchval(COUNT_SQL, topic_id, state_code)
                rows = await _rows(conn, [topic_id, state_code, limit, offset], names)
        except HTTPException:
            raise
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("counted-meetings: topic_meeting not published yet ({})", e)
            span.set_attribute("counted.available", False)
            return await redact_response(CountedMeetingList(state_code=state_code), SNIPPET_FIELDS)
        except Exception as exc:
            logger.exception("counted-meetings failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's meetings are unavailable right now.") from exc
        listed = CountedMeetingList(
            available=True,
            topic_id=topic_id,
            state_code=state_code,
            total=int(total or 0),
            items=[_item(r) for r in rows],
        )
        return await redact_response(listed, SNIPPET_FIELDS)
