"""
What happened next on a curated topic (#1314): the chain from the meetings where it came up to what followed.

``GET /api/topics/{topic}/outcomes?state=&city=``
    One count per step, each with up to three linked examples (source id, link, date, place):

    ``meetings``      meetings whose transcript discussed the topic (``public.topic_meeting_year``, the map's
                      count for every topic, #5103; a copy without that table falls back to the topic's own links).
    ``public``        of those read by the AI, meetings where the public spoke, by side (opposed / mixed / supportive):
                      caption-facts' own query for the same scope and question (``build_v4_lean_sql``), so it is the
                      headline's, Who spoke's and the map's number (#5615). Meetings, never speakers.
    ``actions``       meetings where the council or board acted: advanced (kept, started, approved), blocked (ended,
                      denied), moratorium (data centers) or tabled / put off. The rows the Votes screen counts, one per
                      meeting (``api/topic_actions.py``, #5615).
    ``bills``         the topic's state bills by status (``public.topic_legislation_bill``); a city reads its state.
    ``linked_bills``  meetings in scope that named one of the topic's own state bills, by evidence only
                      (``public.meeting_bill_link``: the bill's number written in the transcript, a decision, the agenda
                      or minutes, in the same state).
    ``next``          what's coming up (``public.topic_upcoming`` from today on) and the state bills still open, as on
                      ``/upcoming`` (#1302).

    Nothing is estimated: a step with no record has ``count: 0`` and the page says "No recorded … yet". A relation that
    is not published, or one with no row at all for the topic (the topic was never built into it), answers that step as
    ``available: false`` (#2633): the page says "not tracked for this topic yet", never a 0.

``{topic}`` is the topic's slug (``water-fluoridation``) or numeric id. Dates go on the wire as ISO strings.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
from core_lib.text import normalize_place_name, place_name_sql
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api import topic_readings as readings
from api.privacy_redaction import TEXT_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_caption_facts import (
    build_lean_sql,
    build_v4_lean_sql,
    split_count,
)
from api.routes.topic_policy import (
    _TOPIC_ID_SQL,
    _iso,
    _state_code,
    _state_name,
    _topic_key,
)
from api.routes.topic_upcoming import _PENDING_SQL
from api.student_events import not_student_event
from api.topic_actions import DATA_CENTERS_TOPIC_ID, actions_sql
from api.topic_readings import TopicSide, youtube_watch_url
from api.ttl_cache import cached_call

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

EXAMPLES = 3
DATA_CENTERS = "data-centers"

#: The public's side (``api/topic_readings.py``) -> the three words the page uses (#1705). Silence is counted apart.
STANCE = {"against": "opposed", "split": "mixed", "for": "supportive"}
#: Outcome -> the four groups of "what officials did".
ACTION = {
    "advanced": "advanced",
    "approved": "advanced",
    "blocked": "blocked",
    "denied": "blocked",
    "moratorium": "moratorium",
    "tabled_or_deferred": "tabled",
}


class Example(BaseModel):
    id: str
    title: str | None = None
    date: str | None = None
    state_code: str | None = None
    jurisdiction_name: str | None = None
    url: str | None = None
    #: A short verbatim line (``<mark>``ed where it is matched text) or the reading's label.
    detail: str | None = None


class Step(BaseModel):
    available: bool = False
    count: int = 0
    examples: list[Example] = []


class PublicStep(Step):
    count: int = Field(
        0,
        description="Meetings where the public spoke: opposed + mixed + supportive. The same number as caption-facts, "
        "/positions and the state map for the same place (#5615).",
    )
    read: int = Field(0, description="Meetings in scope with an AI reading of the public's side (caption-facts' lean_meetings).")
    silent: int = Field(0, description="Read meetings where the public did not speak on the topic, or took no side.")
    by_lean: dict[str, int] = Field(
        {},
        description="opposed = caption-facts public_against_meetings; supportive = public_for_meetings; "
        "mixed = public_split_meetings.",
    )


class ActionStep(Step):
    by_outcome: dict[str, int] = {}


class BillStep(Step):
    by_status: dict[str, int] = {}


class LinkStep(Step):
    bills: int = 0
    by_method: dict[str, int] = {}


class NextStep(Step):
    upcoming: int = 0
    pending_bills: int = 0


class Steps(BaseModel):
    meetings: Step = Step()
    public: PublicStep = PublicStep()
    actions: ActionStep = ActionStep()
    bills: BillStep = BillStep()
    linked_bills: LinkStep = LinkStep()
    next: NextStep = NextStep()


class TopicOutcomes(BaseModel):
    topic: str
    state_code: str | None = None
    state: str | None = None
    city: str | None = None
    steps: Steps = Steps()


# $1 topic, $2 state, $3 normalized city -- every city-scoped query below takes these three (#1719).
_TOPIC_FILTER = "(t.query_id = $1::text OR t.topic_id::text = $1::text)"


def _place_filter(alias: str) -> str:
    """Match state ($2) and whole normalized place name ($3 = normalize_place_name(city)), as caption-facts does (#1719)."""
    return (
        f"($2::text IS NULL OR {alias}.state_code = $2::text)"
        f" AND ($3::text IS NULL OR {place_name_sql(f'{alias}.jurisdiction_name', '$3::text')})"
    )


# #3533: precomputed national + per-state counts and coverage for every step in one indexed read.
# City scope (and serving copies that haven't published topic_outcome_count yet) fall back to the live queries below.
_OUTCOME_COUNTS_SQL = """
    SELECT c.state_code, c.step, c.label, c.n
    FROM topic_outcome_count c JOIN civicsearch_topic t ON t.topic_id = c.topic_id
    WHERE (t.query_id = $1::text OR t.topic_id::text = $1::text)
      AND (c.state_code IS NULL OR c.state_code = $2::text)
"""

# #3529: count curated-topic meetings from the pre-aggregated topic_meeting_year mart (the same source /caption-facts,
# /states, /places and /yoy read, #2004/#2960) instead of scanning topic_transcript_link with count(DISTINCT video_id).
# Falls back to _MEETINGS_TRANSCRIPT_SQL only when a serving copy does not have topic_meeting_year yet.
_MEETINGS_SQL = f"""
    SELECT coalesce(sum(k.meetings), 0)::int AS n
    FROM topic_meeting_year k JOIN civicsearch_topic t ON t.topic_id = k.topic_id
    WHERE {_TOPIC_FILTER} AND {_place_filter('k')} AND k.state_code IS NOT NULL
"""
_MEETINGS_TRANSCRIPT_SQL = f"""
    SELECT count(DISTINCT k.video_id)::int AS n
    FROM topic_transcript_link k JOIN civicsearch_topic t ON t.topic_id = k.topic_id
    WHERE {_TOPIC_FILTER} AND {_place_filter('k')} AND {not_student_event('k')}
"""
_MEETINGS_EX_SQL = f"""
    SELECT k.video_id, k.event_title, k.event_date, k.state_code, k.jurisdiction_name, k.video_url, k.evidence_passage
    FROM topic_transcript_link k
    WHERE k.topic_id = (SELECT t.topic_id FROM civicsearch_topic t WHERE {_TOPIC_FILTER} LIMIT 1)
      AND {_place_filter('k')} AND {not_student_event('k')} AND k.evidence_passage LIKE '%<mark>%'
    ORDER BY k.event_date DESC NULLS LAST, k.video_id
    LIMIT {EXAMPLES}
"""

# Data centers count from topic_meeting_year like every topic, so the figure matches the map (#5103). Only a serving copy
# without that table counts the mention mart.
_MEETINGS_DC_SQL = f"""
    SELECT count(DISTINCT k.video_id)::int AS n
    FROM data_center_meeting_mention k
    WHERE $1::text IS NOT NULL AND {_place_filter('k')} AND {not_student_event('k', 'meeting_title')}
"""
_MEETINGS_DC_EX_SQL = f"""
    SELECT DISTINCT ON (k.meeting_date, k.video_id) k.video_id, k.meeting_title AS event_title,
           k.meeting_date AS event_date, k.state_code, k.jurisdiction_name, k.video_url, k.evidence AS evidence_passage
    FROM data_center_meeting_mention k
    WHERE $1::text IS NOT NULL AND {_place_filter('k')} AND {not_student_event('k', 'meeting_title')} AND k.evidence LIKE '%<mark>%'
    ORDER BY k.meeting_date DESC NULLS LAST, k.video_id, k.passage_index
    LIMIT {EXAMPLES}
"""



def public_examples_sql(proposition_sql: str = "$4") -> str:
    """The newest meetings where the public took a side: the rows caption-facts counts (``v4_stance``), with their title
    and link. $1 = topic id, $2 = state, $3 = normalized city, $4 = the proposition."""
    return f"""
        WITH {readings.v4_stance_ctes(TopicSide.public, proposition_sql)}
        SELECT s.video_id, s.state_code, s.jurisdiction_name, s.meeting_date, s.stance AS label, k.event_title, k.video_url
        FROM v4_stance s
        LEFT JOIN topic_transcript_link k ON k.video_id = s.video_id AND k.topic_id = $1
        WHERE s.state_code IS NOT NULL AND s.stance IN ('for', 'against', 'split')
          AND {_place_filter("s")} AND {not_student_event("k")}
        ORDER BY s.meeting_date DESC NULLS LAST, s.video_id
        LIMIT {EXAMPLES}
    """


_BILLS_SQL = """
    SELECT b.status, count(*)::int AS n
    FROM topic_legislation_bill b
    WHERE (b.topic_query_id = $1::text OR b.topic_id::text = $1::text) AND ($2::text IS NULL OR b.state_code = $2::text)
    GROUP BY b.status
"""
_BILLS_EX_SQL = f"""
    SELECT b.bill_id, b.identifier, b.title, b.status, b.state_code, b.last_action_date, b.last_action_description, b.url
    FROM topic_legislation_bill b
    WHERE (b.topic_query_id = $1::text OR b.topic_id::text = $1::text) AND ($2::text IS NULL OR b.state_code = $2::text)
    ORDER BY array_position(ARRAY['enacted', 'passed_chamber', 'pending', 'failed'], b.status),
             b.last_action_date DESC NULLS LAST, b.identifier
    LIMIT {EXAMPLES}
"""

# Links in scope: a meeting there that named one of the topic's own state bills. (Any bill named at a meeting about the
# topic is not enough: a council meeting that touched data centers also names firefighter and cannabis bills.)
_LINKS_CTE = f"""
    WITH tb AS MATERIALIZED (
        SELECT b.bill_id FROM topic_legislation_bill b
        WHERE (b.topic_query_id = $1::text OR b.topic_id::text = $1::text) AND ($2::text IS NULL OR b.state_code = $2::text)
    ),
    l AS (
        SELECT m.* FROM meeting_bill_link m JOIN tb ON tb.bill_id = m.bill_uid
        WHERE {_place_filter('m')}
    )
"""
_LINKS_SQL = _LINKS_CTE + """
    SELECT count(DISTINCT l.meeting_key)::int AS meetings, count(DISTINCT l.bill_uid)::int AS bills FROM l
"""
_LINKS_METHOD_SQL = _LINKS_CTE + """
    SELECT l.match_method, count(*)::int AS n FROM l GROUP BY l.match_method
"""
_LINKS_EX_SQL = _LINKS_CTE + f"""
    SELECT l.meeting_bill_link_id, l.identifier, l.bill_title, l.meeting_date, l.state_code, l.jurisdiction_name, l.url,
           l.match_text, l.match_method
    FROM l
    ORDER BY l.meeting_date DESC NULLS LAST, l.meeting_bill_link_id
    LIMIT {EXAMPLES}
"""

_UPCOMING_SQL = f"""
    SELECT count(*)::int AS n FROM topic_upcoming u
    WHERE (u.topic_slug = $1::text OR u.topic_id::text = $1::text) AND u.item_date >= current_date
      AND {_place_filter('u')}
"""
_UPCOMING_EX_SQL = f"""
    SELECT u.topic_upcoming_id, u.title, u.item_date, u.state_code, u.jurisdiction_name, u.source_url, u.kind
    FROM topic_upcoming u
    WHERE (u.topic_slug = $1::text OR u.topic_id::text = $1::text) AND u.item_date >= current_date
      AND {_place_filter('u')}
    ORDER BY u.item_date, u.topic_upcoming_id
    LIMIT {EXAMPLES}
"""


# Coverage (#2633): whether a step's mart has ANY row for the topic, anywhere. A topic the mart was never built for answers
# ``available: false`` ("not tracked yet"), never a 0 that reads as a fact; a covered topic with a true 0 stays available.
_COVER_LEAN_SQL = """
    SELECT EXISTS (
        SELECT 1 FROM topic_meeting_lean l JOIN civicsearch_topic t ON t.topic_id = l.topic_id
        WHERE (t.query_id = $1::text OR t.topic_id::text = $1::text)
    ) AS covered
"""
_COVER_BILLS_SQL = """
    SELECT EXISTS (
        SELECT 1 FROM topic_legislation_bill b WHERE (b.topic_query_id = $1::text OR b.topic_id::text = $1::text)
    ) AS covered
"""
# topic_upcoming's build covers every curated topic (#2672): once it is built, a curated topic with nothing upcoming
# is covered with a true 0, not "not tracked yet".
_COVER_UPCOMING_SQL = """
    SELECT (
        EXISTS (SELECT 1 FROM topic_upcoming u WHERE (u.topic_slug = $1::text OR u.topic_id::text = $1::text))
        OR (
            EXISTS (SELECT 1 FROM topic_upcoming)
            AND EXISTS (
                SELECT 1 FROM civicsearch_topic t
                WHERE t.source = 'curated' AND (t.query_id = $1::text OR t.topic_id::text = $1::text)
            )
        )
    ) AS covered
"""


async def _try(conn: Any, sql: str, *args: Any) -> list[Any] | None:
    """Rows, or None when the relation is not published (that step is then unavailable)."""
    try:
        return list(await conn.fetch(sql, *args))
    except asyncpg.exceptions.UndefinedTableError:
        return None


def shape_public(row: Any | None, examples: list[Any] | None) -> PublicStep:
    """The step from caption-facts' own count row (``build_v4_lean_sql`` / ``build_lean_sql``)."""
    if row is None:
        return PublicStep()
    r = dict(row)
    by = {
        "opposed": int(r["public_against_meetings"] or 0),
        "mixed": split_count(r),
        "supportive": int(r["public_for_meetings"] or 0),
    }
    by = {k: n for k, n in by.items() if n}
    return PublicStep(
        available=True,
        count=sum(by.values()),
        read=int(r["lean_meetings"] or 0),
        silent=int(r["public_silent_meetings"] or 0),
        by_lean=by,
        examples=[_reading_example(e) for e in examples or []],
    )


def shape_actions(rows: list[Any] | None) -> ActionStep:
    """The step from ``actions_sql``'s rows, newest first: one per meeting that acted."""
    if rows is None:
        return ActionStep()
    by: dict[str, int] = {}
    for r in rows:
        g = ACTION[r["action"]]
        by[g] = by.get(g, 0) + 1
    return ActionStep(
        available=True,
        count=len(rows),
        by_outcome=by,
        examples=[_reading_example(r, ACTION[r["action"]]) for r in rows[:EXAMPLES]],
    )


def _reading_example(e: Any, label: str | None = None) -> Example:
    return Example(
        id=e["video_id"],
        title=e["event_title"],
        date=_iso(e["meeting_date"]),
        state_code=e["state_code"],
        jurisdiction_name=e["jurisdiction_name"],
        url=e["video_url"] or youtube_watch_url(e["video_id"]),
        detail=label or STANCE.get(e["label"] or "", e["label"]),
    )


OUTCOMES_CACHE_TTL_S = 60.0
# #3408: connections one /outcomes request may hold at once (the shared pool has 20).
OUTCOMES_CONCURRENCY = 4


@router.get("/{topic}/outcomes", response_model=TopicOutcomes)
async def topic_outcomes(
    topic: str = Path(..., description="Topic slug (e.g. water-fluoridation) or numeric topic id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, max_length=80, description="Optional city or government name (needs state)."),
) -> TopicOutcomes:
    """The chain from the meetings where a topic came up to what followed, with linked examples (#1314)."""
    # #3406: about fifteen queries in one go; reuse the answer for a minute (concurrent callers share one run).
    # The cache holds the unredacted model; every response still goes through redact_response (privacy rule).
    cached = await cached_call(
        ("outcomes", topic, state, city),
        OUTCOMES_CACHE_TTL_S,
        lambda: _topic_outcomes_uncached(topic, state, city),
    )
    return await redact_response(cached.model_copy(deep=True), TEXT_FIELDS)


def _counts_from_mart(rows: list[Any], state_code: str | None) -> dict[str, Any]:
    """Unpack topic_outcome_count rows into the exact shapes the live count queries return (#3533). Its ``public_lean`` and
    ``official_action`` steps are not read (#5615): they count the older reading, which no screen counts from now."""
    national = [r for r in rows if r["state_code"] is None]
    scope = [r for r in rows if (r["state_code"].strip() if r["state_code"] else None) == state_code]
    m_total = sum(int(r["n"]) for r in scope if r["step"] == "meetings" and r["label"] == "total")
    bill_rows = [{"status": r["label"], "n": int(r["n"])} for r in scope if r["step"] == "bills"]
    link_meetings = sum(int(r["n"]) for r in scope if r["step"] == "links" and r["label"] == "meetings")
    link_bills = sum(int(r["n"]) for r in scope if r["step"] == "links" and r["label"] == "bills")
    link_methods = [
        {"match_method": r["label"][7:], "n": int(r["n"])}
        for r in scope
        if r["step"] == "links" and r["label"].startswith("method:")
    ]
    up_total = sum(int(r["n"]) for r in scope if r["step"] == "upcoming" and r["label"] == "upcoming")
    pend_total = sum(int(r["n"]) for r in scope if r["step"] == "upcoming" and r["label"] == "pending_bills")
    return {
        "m_rows": [{"n": m_total}],
        "bill_rows": bill_rows,
        "link_rows": [{"meetings": link_meetings, "bills": link_bills}],
        "link_methods": link_methods,
        "up_rows": [{"n": up_total}],
        "pend_rows": [{"total": pend_total}] if pend_total else [],
        "bills_covered": any(r["step"] == "bills" for r in national),
        "upcoming_covered": any(r["step"] == "upcoming" and r["label"] == "covered" for r in national),
    }


async def _topic_outcomes_uncached(topic: str, state: str | None, city: str | None) -> TopicOutcomes:
    key = _topic_key(topic)
    state_code = _state_code(state)
    city_name = city.strip() if city and city.strip() and state_code else None
    city_norm = normalize_place_name(city_name) or None if city_name else None
    dc = key in (DATA_CENTERS, str(DATA_CENTERS_TOPIC_ID))
    # Every city-scoped step uses the normalized whole place name, matching caption-facts (#1719).
    args = (key, state_code, city_norm)
    with tracer.start_as_current_span("topics.outcomes") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.city", city_name or "")
        try:
            pool = await get_db_pool()
            # #3408: the steps' queries are independent, so they run concurrently, each on its own pooled connection
            # (an asyncpg connection runs one query at a time), at most OUTCOMES_CONCURRENCY at once per request.
            gate = asyncio.Semaphore(OUTCOMES_CONCURRENCY)

            async def q(sql: str, *a: Any) -> list[Any] | None:
                async with gate, pool.acquire() as conn:
                    return await _try(conn, sql, *a)

            async def cov(sql: str) -> bool:
                rows = await q(sql, key)
                return bool(rows and rows[0]["covered"])

            async def nothing() -> list[Any]:
                return []

            async def lean_cover() -> bool:
                # Data centers read their own lean mart, so the generic one is not the test for them.
                return True if dc else await cov(_COVER_LEAN_SQL)

            async def public_step(tid: int | None) -> PublicStep:
                """The public's side, by caption-facts' own query and choice of question (#5615)."""
                if tid is None:
                    return PublicStep()
                async with gate, pool.acquire() as conn:
                    choice = await readings.resolve_proposition(
                        conn, tid, None, state_code=state_code, city_like=city_norm
                    )
                if choice is None:
                    # A copy without the newer reading: the older one, as caption-facts reads it, and only if it has the topic.
                    if not await lean_cover():
                        return PublicStep()
                    sql, params = build_lean_sql(tid, state_code, city_norm)
                    rows = await q(sql, *params)
                    return shape_public(rows[0] if rows else None, None)
                sql, params = build_v4_lean_sql(tid, state_code, city_norm, TopicSide.public, choice.slug)
                rows, examples = await asyncio.gather(
                    q(sql, *params), q(public_examples_sql(), tid, state_code, city_norm, choice.slug)
                )
                return shape_public(rows[0] if rows else None, examples)

            async def action_step(tid: int | None) -> ActionStep:
                if tid is None or not await lean_cover():
                    return ActionStep()
                return shape_actions(await q(actions_sql(dc), tid, state_code, city_norm))

            async with gate, pool.acquire() as conn:
                found = await conn.fetchval(_TOPIC_ID_SQL, key)
            topic_id = int(found) if found is not None else None

            mart_rows = await q(_OUTCOME_COUNTS_SQL, key, state_code) if city_norm is None else None
            if mart_rows is not None:
                counts = _counts_from_mart(mart_rows, state_code)
                m_rows = counts["m_rows"]
                bill_rows = counts["bill_rows"]
                link_rows = counts["link_rows"]
                link_methods = counts["link_methods"]
                up_rows = counts["up_rows"]
                pend_rows = counts["pend_rows"]
                bills_covered = counts["bills_covered"]
                upcoming_covered = counts["upcoming_covered"]
                public, actions, m_ex, bill_ex, link_ex, up_ex = await asyncio.gather(
                    public_step(topic_id),
                    action_step(topic_id),
                    q(_MEETINGS_DC_EX_SQL if dc else _MEETINGS_EX_SQL, *args) if m_rows[0]["n"] > 0 else nothing(),
                    q(_BILLS_EX_SQL, key, state_code) if bill_rows else nothing(),
                    q(_LINKS_EX_SQL, *args) if link_rows[0]["meetings"] > 0 else nothing(),
                    q(_UPCOMING_EX_SQL, *args) if up_rows[0]["n"] > 0 else nothing(),
                )
                m_ex, bill_ex, link_ex, up_ex = m_ex or [], bill_ex or [], link_ex or [], up_ex or []
            else:

                async def meetings() -> list[Any] | None:
                    rows = await q(_MEETINGS_SQL, *args)
                    if rows is None:
                        rows = await q(_MEETINGS_DC_SQL if dc else _MEETINGS_TRANSCRIPT_SQL, *args)
                    return rows

                (
                    public, actions, m_rows, m_ex, bill_rows, bill_ex,
                    link_rows, link_methods, link_ex, up_rows, up_ex, pend_rows,
                    bills_covered, upcoming_covered,
                ) = await asyncio.gather(
                    public_step(topic_id),
                    action_step(topic_id),
                    meetings(),
                    q(_MEETINGS_DC_EX_SQL if dc else _MEETINGS_EX_SQL, *args),
                    q(_BILLS_SQL, key, state_code),
                    q(_BILLS_EX_SQL, key, state_code),
                    q(_LINKS_SQL, *args),
                    q(_LINKS_METHOD_SQL, *args),
                    q(_LINKS_EX_SQL, *args),
                    q(_UPCOMING_SQL, *args),
                    q(_UPCOMING_EX_SQL, *args),
                    q(_PENDING_SQL, key, state_code, 1),
                    cov(_COVER_BILLS_SQL),
                    cov(_COVER_UPCOMING_SQL),
                )
                m_ex, bill_ex, link_methods, link_ex, up_ex = (
                    m_ex or [], bill_ex or [], link_methods or [], link_ex or [], up_ex or []
                )
        except Exception as exc:
            logger.exception("topic outcomes failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's outcomes are unavailable right now.") from exc

    steps = Steps(
        meetings=Step(
            available=m_rows is not None,
            count=int(m_rows[0]["n"]) if m_rows else 0,
            examples=[
                Example(
                    id=e["video_id"], title=e["event_title"], date=_iso(e["event_date"]), state_code=e["state_code"],
                    jurisdiction_name=e["jurisdiction_name"], url=e["video_url"], detail=e["evidence_passage"],
                )
                for e in m_ex
            ],
        ),
        public=public,
        actions=actions,
        bills=BillStep(
            available=bill_rows is not None,
            count=sum(int(r["n"]) for r in bill_rows or []),
            by_status={r["status"]: int(r["n"]) for r in bill_rows or []},
            examples=[
                Example(
                    id=e["bill_id"], title=f"{e['identifier']}: {e['title']}" if e["identifier"] else e["title"],
                    date=_iso(e["last_action_date"]), state_code=e["state_code"], url=e["url"],
                    detail=e["status"],
                )
                for e in bill_ex
            ],
        ),
        linked_bills=LinkStep(
            available=link_rows is not None,
            count=int(link_rows[0]["meetings"]) if link_rows else 0,
            bills=int(link_rows[0]["bills"]) if link_rows else 0,
            by_method={r["match_method"]: int(r["n"]) for r in link_methods},
            examples=[
                Example(
                    id=e["meeting_bill_link_id"],
                    title=f"{e['state_code']} {e['identifier']}" + (f": {e['bill_title']}" if e["bill_title"] else ""),
                    date=_iso(e["meeting_date"]), state_code=e["state_code"], jurisdiction_name=e["jurisdiction_name"],
                    url=e["url"], detail=e["match_text"],
                )
                for e in link_ex
            ],
        ),
        next=NextStep(
            available=up_rows is not None,
            upcoming=int(up_rows[0]["n"]) if up_rows else 0,
            pending_bills=int(pend_rows[0]["total"]) if pend_rows else 0,
            examples=[
                Example(
                    id=e["topic_upcoming_id"], title=e["title"], date=_iso(e["item_date"]), state_code=e["state_code"],
                    jurisdiction_name=e["jurisdiction_name"], url=e["source_url"], detail=e["kind"],
                )
                for e in up_ex
            ],
        ),
    )
    steps.next.count = steps.next.upcoming + steps.next.pending_bills
    # #2633: a step whose mart has no row for this topic is "not tracked yet", not a count of 0 (public and actions say
    # so themselves).
    steps.bills.available = steps.bills.available and bills_covered
    steps.linked_bills.available = steps.linked_bills.available and bills_covered
    steps.next.available = steps.next.available and (upcoming_covered or bills_covered)
    return TopicOutcomes(
        topic=key, state_code=state_code, state=_state_name(None, state_code), city=city_name, steps=steps
    )
