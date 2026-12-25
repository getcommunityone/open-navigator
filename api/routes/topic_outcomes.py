"""
What happened next on a curated topic (#1314): the chain from the meetings where it came up to what followed.

``GET /api/topics/{topic}/outcomes?state=&city=``
    One count per step, each with up to three linked examples (source id, link, date, place):

    ``meetings``      meetings whose transcript discussed the topic (``public.topic_meeting_year``, the map's
                      count for every topic, #5103; a copy without that table falls back to the topic's own links).
    ``public``        of those read by the AI (Jev), meetings where the public spoke, by lean (opposed / mixed /
                      supportive): ``topic_meeting_lean.public_lean``, or ``data_center_meeting_lean`` for data centers.
                      Meetings, never speakers. Keyword false hits (``excluded_no_item``) are left out.
    ``actions``       meetings where the council or board acted, in the same reading: advanced (kept, started, approved),
                      blocked (ended, denied), moratorium (data centers) or tabled / put off.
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

from api.privacy_redaction import TEXT_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_caption_facts import LEAN_COUNTED_SQL, PUBLIC_STANCE_SQL
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key
from api.routes.topic_upcoming import _PENDING_SQL
from api.student_events import not_student_event
from api.topic_readings import youtube_watch_url
from api.ttl_cache import cached_call

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

EXAMPLES = 3
DATA_CENTERS = "data-centers"

#: Public lean -> the three words the page uses. Silence is counted apart.
LEAN = {
    "mostly_opposed": "opposed",
    "mixed": "mixed",
    "mostly_supportive": "supportive",
    "mostly_supported": "supportive",
}
#: The public's stance (``PUBLIC_STANCE_SQL``, shared with caption-facts) -> the three words the page uses (#1705).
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
        description="Meetings where the public spoke: opposed + mixed + supportive. Same definition as caption-facts "
        "(public_against, public_for and split meetings; #1705).",
    )
    read: int = Field(0, description="Meetings in scope with an AI reading, keyword false hits included (as caption-facts' lean_meetings).")
    silent: int = Field(0, description="Read meetings where the public did not speak on the topic.")
    by_lean: dict[str, int] = Field(
        {},
        description="opposed = caption-facts public_against_meetings (mostly opposed, P >= 0.7); supportive = "
        "public_for_meetings (mostly supportive, P >= 0.7); mixed = split meetings (mixed, or a lean under P 0.7). "
        "Before #1705 this applied no P threshold and left out keyword false hits, so it differed from caption-facts.",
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

# The AI reading, one row per meeting: lean and outcome in the topic's own words.
_READING_GENERIC = """
    SELECT l.video_id, l.state_code, l.jurisdiction_name, l.meeting_date, l.public_lean AS lean,
           l.outcome_group AS outcome
    FROM topic_meeting_lean l JOIN civicsearch_topic t ON t.topic_id = l.topic_id
    WHERE (t.query_id = $1::text OR t.topic_id::text = $1::text) AND NOT coalesce(l.excluded_no_item, false)
"""
_READING_DC = """
    SELECT d.video_id, d.state_code, d.jurisdiction_name, d.meeting_date, d.public_lean AS lean,
           d.dc_outcome AS outcome
    FROM data_center_meeting_lean d
    -- $1 (the topic) is data-centers here; named so every query takes the same three parameters.
    WHERE $1::text IS NOT NULL AND NOT coalesce(d.excluded_no_item, false) AND d.dc_outcome IS DISTINCT FROM 'no_data_center_item'
"""


# The public's reading, one row per meeting, on caption-facts' definition (#1705): every meeting the AI read, less the
# keyword false hits (LEAN_COUNTED_SQL, #1717), the stance from the shared PUBLIC_STANCE_SQL. Place is matched like
# caption-facts across every step (#1719), so $3 is normalize_place_name(city).
_PUBLIC_PLACE = _place_filter("l")
_PUBLIC_READING_GENERIC = f"""
    SELECT l.video_id, l.state_code, l.jurisdiction_name, l.meeting_date, {PUBLIC_STANCE_SQL} AS stance
    FROM topic_meeting_lean l JOIN civicsearch_topic t ON t.topic_id = l.topic_id
    WHERE (t.query_id = $1::text OR t.topic_id::text = $1::text) AND {_PUBLIC_PLACE} AND {LEAN_COUNTED_SQL}
"""
_PUBLIC_READING_DC = f"""
    SELECT l.video_id, l.state_code, l.jurisdiction_name, l.meeting_date, {PUBLIC_STANCE_SQL} AS stance
    FROM data_center_meeting_lean l
    WHERE $1::text IS NOT NULL AND {_PUBLIC_PLACE} AND {LEAN_COUNTED_SQL}
"""


def _reading_sql(dc: bool) -> str:
    return _READING_DC if dc else _READING_GENERIC


def public_counts_sql(dc: bool) -> str:
    """Meetings per public stance in scope (against / for / split / silent / NULL)."""
    reading = _PUBLIC_READING_DC if dc else _PUBLIC_READING_GENERIC
    return f"WITH r AS ({reading}) SELECT r.stance, count(*)::int AS n FROM r GROUP BY r.stance"


def _action_counts_sql(dc: bool) -> str:
    return f"""
        WITH r AS ({_reading_sql(dc)})
        SELECT r.outcome, count(*)::int AS n FROM r WHERE {_place_filter('r')} GROUP BY r.outcome
    """


def _examples_sql(dc: bool, column: str, values: tuple[str, ...], public: bool = False) -> str:
    vals = ", ".join(f"'{v}'" for v in values)
    reading = (_PUBLIC_READING_DC if dc else _PUBLIC_READING_GENERIC) if public else _reading_sql(dc)
    place = "TRUE" if public else _place_filter("r")
    if dc:
        # Exclude student-event videos before LIMIT so outcome/public lists never surface them (#2030).
        student_ok = not_student_event("x", "meeting_title")
        return f"""
            WITH r AS ({reading}),
            top AS (
                SELECT r.* FROM r
                WHERE {place} AND r.{column} IN ({vals})
                  AND NOT EXISTS (
                      SELECT 1 FROM data_center_meeting_mention x
                      WHERE x.video_id = r.video_id AND NOT ({student_ok})
                  )
                ORDER BY r.meeting_date DESC NULLS LAST, r.video_id
                LIMIT {EXAMPLES}
            )
            SELECT top.video_id, top.state_code, top.jurisdiction_name, top.meeting_date, top.{column} AS label,
                   k.meeting_title AS event_title, k.video_url
            FROM top
            LEFT JOIN LATERAL (
                SELECT x.meeting_title, x.video_url FROM data_center_meeting_mention x
                WHERE x.video_id = top.video_id AND {student_ok} LIMIT 1
            ) k ON TRUE
            ORDER BY top.meeting_date DESC NULLS LAST, top.video_id
        """
    # The newest few first, excluding student-event videos before LIMIT, then their titles and links (#2030).
    student_ok = not_student_event("x")
    return f"""
        WITH r AS ({reading}),
        tp AS (SELECT topic_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1),
        top AS (
            SELECT r.* FROM r
            WHERE {place} AND r.{column} IN ({vals})
              AND NOT EXISTS (
                  SELECT 1 FROM topic_transcript_link x, tp
                  WHERE x.video_id = r.video_id AND x.topic_id = tp.topic_id AND NOT ({student_ok})
              )
            ORDER BY r.meeting_date DESC NULLS LAST, r.video_id
            LIMIT {EXAMPLES}
        )
        SELECT top.video_id, top.state_code, top.jurisdiction_name, top.meeting_date, top.{column} AS label,
               k.event_title, k.video_url
        FROM top
        LEFT JOIN LATERAL (
            SELECT x.event_title, x.video_url FROM topic_transcript_link x, tp
            WHERE x.video_id = top.video_id AND x.topic_id = tp.topic_id AND {student_ok} LIMIT 1
        ) k ON TRUE
        ORDER BY top.meeting_date DESC NULLS LAST, top.video_id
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


def shape_public(rows: list[Any] | None, examples: list[Any] | None) -> PublicStep:
    if rows is None:
        return PublicStep()
    by: dict[str, int] = {}
    silent = read = 0
    for r in rows:
        n = int(r["n"])
        read += n
        if r["stance"] == "silent":
            silent += n
        elif r["stance"] in STANCE:
            by[STANCE[r["stance"]]] = by.get(STANCE[r["stance"]], 0) + n
    return PublicStep(
        available=True,
        count=sum(by.values()),
        read=read,
        silent=silent,
        by_lean=by,
        examples=[_reading_example(e) for e in examples or []],
    )


def shape_actions(rows: list[Any] | None, examples: list[Any] | None) -> ActionStep:
    if rows is None:
        return ActionStep()
    by: dict[str, int] = {}
    for r in rows:
        g = ACTION.get(r["outcome"] or "")
        if g:
            by[g] = by.get(g, 0) + int(r["n"])
    return ActionStep(
        available=True,
        count=sum(by.values()),
        by_outcome=by,
        examples=[_reading_example(e, ACTION.get(e["label"] or "")) for e in examples or []],
    )


def _reading_example(e: Any, label: str | None = None) -> Example:
    return Example(
        id=e["video_id"],
        title=e["event_title"],
        date=_iso(e["meeting_date"]),
        state_code=e["state_code"],
        jurisdiction_name=e["jurisdiction_name"],
        url=e["video_url"] or youtube_watch_url(e["video_id"]),
        detail=label or STANCE.get(e["label"] or "", LEAN.get(e["label"] or "", e["label"])),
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


def _counts_from_mart(rows: list[Any], state_code: str | None, dc: bool) -> dict[str, Any]:
    """Unpack topic_outcome_count rows into the exact shapes the live count queries return (#3533)."""
    national = [r for r in rows if r["state_code"] is None]
    scope = [r for r in rows if (r["state_code"].strip() if r["state_code"] else None) == state_code]
    m_total = sum(int(r["n"]) for r in scope if r["step"] == "meetings" and r["label"] == "total")
    lean_rows = [
        {"stance": None if r["label"] == "other" else r["label"], "n": int(r["n"])}
        for r in scope
        if r["step"] == "public_lean"
    ]
    act_rows = [
        {"outcome": None if r["label"] == "other" else r["label"], "n": int(r["n"])}
        for r in scope
        if r["step"] == "official_action"
    ]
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
        "lean_rows": lean_rows,
        "act_rows": act_rows,
        "bill_rows": bill_rows,
        "link_rows": [{"meetings": link_meetings, "bills": link_bills}],
        "link_methods": link_methods,
        "up_rows": [{"n": up_total}],
        "pend_rows": [{"total": pend_total}] if pend_total else [],
        "lean_covered": True if dc else any(r["step"] == "public_lean" for r in national),
        "bills_covered": any(r["step"] == "bills" for r in national),
        "upcoming_covered": any(r["step"] == "upcoming" and r["label"] == "covered" for r in national),
    }


async def _topic_outcomes_uncached(topic: str, state: str | None, city: str | None) -> TopicOutcomes:
    key = _topic_key(topic)
    state_code = _state_code(state)
    city_name = city.strip() if city and city.strip() and state_code else None
    city_norm = normalize_place_name(city_name) or None if city_name else None
    dc = key == DATA_CENTERS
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

            mart_rows = await q(_OUTCOME_COUNTS_SQL, key, state_code) if city_norm is None else None
            if mart_rows is not None:
                counts = _counts_from_mart(mart_rows, state_code, dc)
                m_rows = counts["m_rows"]
                lean_rows = counts["lean_rows"]
                act_rows = counts["act_rows"]
                bill_rows = counts["bill_rows"]
                link_rows = counts["link_rows"]
                link_methods = counts["link_methods"]
                up_rows = counts["up_rows"]
                pend_rows = counts["pend_rows"]
                lean_covered = counts["lean_covered"]
                bills_covered = counts["bills_covered"]
                upcoming_covered = counts["upcoming_covered"]
                m_ex, lean_ex, act_ex, bill_ex, link_ex, up_ex = await asyncio.gather(
                    q(_MEETINGS_DC_EX_SQL if dc else _MEETINGS_EX_SQL, *args) if m_rows[0]["n"] > 0 else nothing(),
                    q(_examples_sql(dc, "stance", tuple(STANCE), public=True), *args)
                    if any(r["stance"] in STANCE for r in lean_rows)
                    else nothing(),
                    q(_examples_sql(dc, "outcome", tuple(ACTION)), *args)
                    if any(ACTION.get(r["outcome"] or "") for r in act_rows)
                    else nothing(),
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

                async def lean_cover() -> bool:
                    # Data centers read their own lean mart, so the generic one is not the test for them.
                    return True if dc else await cov(_COVER_LEAN_SQL)

                (
                    m_rows, m_ex, lean_rows, lean_ex, act_rows, act_ex, bill_rows, bill_ex,
                    link_rows, link_methods, link_ex, up_rows, up_ex, pend_rows,
                    lean_covered, bills_covered, upcoming_covered,
                ) = await asyncio.gather(
                    meetings(),
                    q(_MEETINGS_DC_EX_SQL if dc else _MEETINGS_EX_SQL, *args),
                    q(public_counts_sql(dc), *args),
                    q(_examples_sql(dc, "stance", tuple(STANCE), public=True), *args),
                    q(_action_counts_sql(dc), *args),
                    q(_examples_sql(dc, "outcome", tuple(ACTION)), *args),
                    q(_BILLS_SQL, key, state_code),
                    q(_BILLS_EX_SQL, key, state_code),
                    q(_LINKS_SQL, *args),
                    q(_LINKS_METHOD_SQL, *args),
                    q(_LINKS_EX_SQL, *args),
                    q(_UPCOMING_SQL, *args),
                    q(_UPCOMING_EX_SQL, *args),
                    q(_PENDING_SQL, key, state_code, 1),
                    lean_cover(),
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
        public=shape_public(lean_rows, lean_ex),
        actions=shape_actions(act_rows, act_ex),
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
    # #2633: a step whose mart has no row for this topic is "not tracked yet", not a count of 0.
    steps.public.available = steps.public.available and lean_covered
    steps.actions.available = steps.actions.available and lean_covered
    steps.bills.available = steps.bills.available and bills_covered
    steps.linked_bills.available = steps.linked_bills.available and bills_covered
    steps.next.available = steps.next.available and (upcoming_covered or bills_covered)
    return TopicOutcomes(
        topic=key, state_code=state_code, state=_state_name(None, state_code), city=city_name, steps=steps
    )
