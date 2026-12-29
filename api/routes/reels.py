"""Ready-to-play clips for the Reels page (#5432).

``GET /api/reels?topic=&place=&theme=&state=&meeting=&q=&limit=&offset=``

Reads ``public.decision_clip`` (one row per decision with a playable YouTube moment) and, when a topic is asked,
``public.decision_clip_topic``. Both are dbt models: nothing is derived here. Listings that hold unsafe words are left
out of the items and the total (``api.content_safety``), and headlines pass through name redaction (#1468). ``q`` is matched
after that, on the words we serve (#5589, ``api/reel_search.py``).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import is_unsafe, safe_sql
from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response
from api.reel_search import is_match, matched_text, search_words
from api.routes.search_postgres import get_db_pool
from api.routes.topics import _DETAIL_SQL

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

_COLUMNS = """c.event_decision_id, c.event_meeting_id, c.video_id, c.window_start_seconds, c.clip_end_seconds,
    c.headline, c.jurisdiction_id, c.jurisdiction_name, c.state_code, c.state, c.body_name, c.meeting_date,
    c.outcome, c.vote_yes, c.vote_no,
    (SELECT e.decision_statement FROM event_decision e WHERE e.event_decision_id = c.event_decision_id
     ORDER BY e.extracted_at DESC LIMIT 1) AS decision_statement"""
_SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
# Every meeting's first clip, newest meeting first, then every meeting's second clip, and so on.
_ALL_ORDER = "c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.event_decision_id"
# Within one topic or place: the newest meetings' clips.
_FILTERED_ORDER = "c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.event_decision_id"
# Within one meeting: as it happened, like the Topic map's timeline.
_MEETING_ORDER = "c.window_start_seconds, c.event_decision_id"
#: The decision's own theme, from its latest reading. The Topic map counts themes with the same join, so the counts match.
THEME_JOIN = """ JOIN LATERAL (
        SELECT e.primary_theme FROM event_decision e
        WHERE e.event_decision_id = c.event_decision_id ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true"""


def _queries(
    topic_id: int | None,
    place: str | None,
    theme: str | None = None,
    *,
    state: str | None = None,
    meeting: int | None = None,
    newest: bool = False,
) -> tuple[str, str, list[int | str]]:
    """(count SQL, items SQL, filter parameters). The items SQL takes LIMIT and OFFSET after the filter parameters.
    ``newest`` asks for the newest meetings first with no filter, as a search does.

    Only fixed text goes into the SQL; the reader's values are bound parameters.
    """
    source, where, params = "decision_clip c", [_SAFE], []
    if topic_id is not None:
        params.append(topic_id)
        source += " JOIN decision_clip_topic t ON t.event_decision_id = c.event_decision_id"
        where.append(f"t.topic_id = ${len(params)}::int")
    if place is not None:
        params.append(place)
        where.append(f"c.jurisdiction_id = ${len(params)}::text")
    if theme is not None:
        params.append(theme)
        source += THEME_JOIN
        where.append(f"d.primary_theme = ${len(params)}::text")
    if state is not None:
        params.append(state)
        where.append(f"c.state_code = ${len(params)}::text")
    if meeting is not None:
        params.append(meeting)
        where.append(f"c.event_meeting_id = ${len(params)}::int")
    body = f"FROM {source} WHERE {' AND '.join(where)}"
    order = _MEETING_ORDER if meeting is not None else _FILTERED_ORDER if params or newest else _ALL_ORDER
    page = f"LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}"
    return f"SELECT count(*) {body}", f"SELECT {_COLUMNS} {body} ORDER BY {order} {page}", params


class ReelClip(WithDecisionSentence):
    event_decision_id: str
    event_meeting_id: int
    video_id: str
    start_seconds: float
    #: Where the page stops playing: at most 60 seconds after ``start_seconds``.
    end_seconds: float
    headline: str
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    body_name: str | None = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    meeting_date: str | None = None
    #: The record's own word for what was decided ("Approved", "Tabled"); null when the record has none.
    outcome: str | None = None
    #: Null when the record has no count; never 0 in its place.
    vote_yes: int | None = None
    vote_no: int | None = None
    #: With ``q``: the headline or the decision's sentence that has the words, ``<mark>`` around them. Null without ``q``, and
    #: when only the place, the body or the state has them.
    matched_text: str | None = None


class ReelList(BaseModel):
    items: list[ReelClip]
    #: Clips matching the same filters as ``items``.
    total: int
    #: The slug the ``topic`` filter resolved to; null when no topic was asked.
    topic: str | None = None
    #: The ``place`` filter as asked; null when no place was asked.
    place: str | None = None
    #: The ``theme``, ``state``, ``meeting`` and ``q`` filters as asked; null when not asked.
    theme: str | None = None
    state: str | None = None
    meeting: int | None = None
    q: str | None = None
    limit: int
    offset: int


def _clip(r) -> ReelClip:
    return ReelClip(
        event_decision_id=r["event_decision_id"],
        event_meeting_id=r["event_meeting_id"],
        video_id=r["video_id"],
        start_seconds=float(r["window_start_seconds"]),
        end_seconds=float(r["clip_end_seconds"]),
        headline=r["headline"],
        decision_statement=r["decision_statement"],
        jurisdiction_id=r["jurisdiction_id"],
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        body_name=r["body_name"],
        meeting_date=r["meeting_date"].isoformat() if r["meeting_date"] else None,
        outcome=r["outcome"],
        vote_yes=r["vote_yes"],
        vote_no=r["vote_no"],
    )


async def _search(clips: list[ReelClip], q: str) -> list[ReelClip]:
    """The clips whose served words match, each with its ``matched_text``.

    The first look, at the words as recorded, only saves the filter work on clips that can't match. The second, after the
    filter, is the one that counts: a name or an address we don't show finds nothing. A search can show the decision's
    sentence, so a clip whose sentence has unsafe words is never found by one.
    """
    words = search_words(q)
    near = [c for c in clips if is_match(c, words) and not is_unsafe(c.decision_statement)]
    await redact_response(near, SNIPPET_FIELDS | {"outcome"})
    found = [c for c in near if is_match(c, words)]
    for c in found:
        c.matched_text = matched_text(c, words)
    return found


@router.get("", response_model=ReelList)
async def list_reels(
    topic: str | None = Query(None, description="Optional topic slug (query_id) or numeric id."),
    place: str | None = Query(
        None, min_length=1, max_length=120, description="Optional jurisdiction_id of one place, e.g. mobile_0150000."
    ),
    theme: str | None = Query(
        None, min_length=1, max_length=120, description="Optional theme, as GET /api/reels/overview lists it, e.g. Zoning and Land Use."
    ),
    state: str | None = Query(None, pattern="^[A-Z]{2}$", description="Optional state, two capital letters, e.g. AL."),
    meeting: int | None = Query(
        None, ge=1, le=2_147_483_647, description="Optional event_meeting_id: that meeting's clips, in the order they happened."
    ),
    q: str | None = Query(
        None,
        min_length=2,
        max_length=80,
        description="Optional words, all of which have to be in the clip's headline, decision sentence, place, body or state name.",
    ),
    limit: int = Query(12, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> ReelList:
    """Clips of meeting decisions that can be played now. Without a topic, one clip from each of the newest meetings
    comes first; with a topic, place, theme, state or words (or several), the newest meetings' clips; with a meeting, its
    clips in the order they happened. A filter or known topic with no clips is an empty list; an unknown topic is 404."""
    ref = (topic or "").strip()
    with tracer.start_as_current_span("reels-list") as span:
        span.set_attribute("reels.topic", ref)
        span.set_attribute("reels.place", place or "")
        span.set_attribute("reels.theme", theme or "")
        span.set_attribute("reels.state", state or "")
        span.set_attribute("reels.meeting", meeting or 0)
        # That there was a search, not its words. (The request's own span has the address, as for every search here.)
        span.set_attribute("reels.search", q is not None)
        span.set_attribute("reels.limit", limit)
        span.set_attribute("reels.offset", offset)
        slug: str | None = None
        topic_id: int | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if ref:
                    # The lookup GET /api/topics/{ref}/status uses: slug or id, a curated topic first (#4361).
                    found = await conn.fetchrow(_DETAIL_SQL, ref)
                    if found is None:
                        raise HTTPException(status_code=404, detail="Unknown topic.")
                    slug, topic_id = found["query_id"], found["topic_id"]
                count_sql, items_sql, params = _queries(
                    topic_id, place, theme, state=state, meeting=meeting, newest=q is not None
                )
                # A search reads every clip the other filters leave, and pages what matches.
                page = (limit, offset) if q is None else (None, 0)
                with tracer.start_as_current_span("reels-list.query"):
                    total = await conn.fetchval(count_sql, *params)
                    rows = await conn.fetch(items_sql, *params, *page)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("reels list failed")
            span.record_exception(exc)
            # A failed query is not "no clips" (#816).
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from exc

        # A second check in Python (AGENTS.md, "Content safety"). SQL is the count's source; say so if the two differ.
        safe = [r for r in rows if not is_unsafe(r["headline"], r["body_name"], r["jurisdiction_name"], r["outcome"])]
        dropped = len(rows) - len(safe)
        if dropped:
            logger.warning("reels: Python filter dropped {} row(s) after SQL safe_sql() (topic={})", dropped, slug)
        total = max(int(total or 0) - dropped, 0)
        items = [_clip(r) for r in safe]
        if q is not None:
            items = await _search(items, q)
            total, items = len(items), items[offset : offset + limit]
        span.set_attribute("reels.total", total)
        return await redact_response(
            ReelList(
                items=items,
                total=total,
                topic=slug,
                place=place,
                theme=theme,
                state=state,
                meeting=meeting,
                q=q,
                limit=limit,
                offset=offset,
            ),
            SNIPPET_FIELDS | {"outcome"},
        )
