"""
Flat, paginated meeting-browse endpoint: GET /api/meetings.

The meeting-grain analogue of the flat decision-browse list
(api/routes/decision_browse.py). Returns a single flat page of meeting cards —
one row per meeting — read straight off the already-modeled public.meeting_browse
serving view. NO transformation logic lives here: the per-meeting rollups
(decision_count / question_count / topic_link_count / top_interestingness_score)
are produced upstream in dbt; this endpoint only filters, orders, paginates, and
shapes rows for the wire.

Filters are all query-time (no new dbt models):
- topic_id    -> EXISTS over public.meeting_topic_link (link_type='civicsearch_topic')
- theme       -> EXISTS over public.meeting_topic_link (link_type='canonical_theme')
- question_id -> EXISTS over public.meeting_question_link
- state       -> normalize_state_input() -> mb.state_code
- city / q    -> ILIKE over the display columns
- body_type   -> the governing body that held the meeting (#2822): joins the served
                 public.meeting_body_type view on video_id for every leg of the list
                 (meeting_browse, recent_transcribed_meeting, and Open Publica, whose
                 transcripts are keyed 'openpublica:' || meeting_id). Each card carries
                 nullable body_type / body_type_label from the same LEFT JOIN, so a
                 meeting without a body row still shows.

GET /api/meetings/bodies lists the body types of the meetings search lists in a place
(state, optional city / jurisdiction_id) with counts: the same analysed-meeting and
transcript legs, and the same place match, as search's meeting count (count_events),
each meeting's body read from public.meeting_body_type (#2866). It
needs no ordering care: the meeting detail router is /meeting (singular), so nothing
shadows /meetings/bodies.

Recent, not-yet-analyzed meetings (#509): with sort=recent and no content filter
(topic_id / theme / question_id), the page also includes rows from
public.recent_transcribed_meeting: meetings transcribed in the last 180 days that
have no AI analysis yet (meeting_browse only holds analyzed meetings, so the
homepage "What's New" rail otherwise stopped where analysis stopped). They come back
with ``analyzed: false``, ``meeting_id: null``, no decision/question counts, their
``video_url``, and, when the transcript matched a curated topic or question, the
stored verbatim ``evidence`` passage (<mark>ed in dbt; no transcript text is read
here, #496) plus its ``jump_url``. A video meeting_browse already serves is never
repeated, so a meeting switches to its analyzed card as soon as it is analyzed. In
recent mode, dates later than today are left out (#472).

Patterns mirror decision_browse.py: asyncpg pool via get_db_pool(), an
OpenTelemetry span around the query work, and the wire-format rule (the meeting
`date` is serialized as an ISO 'YYYY-MM-DD' string or null). meeting_date is TEXT
in the view, so it is coerced to a real date in SQL (``mb.meeting_date::date``,
NULL on a malformed value) and rendered ISO in Python.
"""
from __future__ import annotations

from typing import Any, List, Literal, Optional

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.data_centers import jump_url
from api.routes.search_postgres import get_db_pool, normalize_state_input
from api.place_scope import clean_place_id, place_meeting_ids_sql
from api.headline import HEADLINE_COLS, HeadlineFields, headline_fields, headline_join
from api.privacy_redaction import DECISION_JSON_FIELDS, TEXT_FIELDS, redact_response

router = APIRouter(prefix="/meetings", tags=["meetings"])

tracer = trace.get_tracer(__name__)


BodyType = Literal[
    "council", "county_commission", "school_board", "planning_zoning", "committee",
    "board_of_health", "parks_recreation", "housing_authority", "other_board",
]


class MeetingCard(HeadlineFields):
    """A single meeting browse card — real data only; NULL/0/empty are honest.

    ``analyzed`` is False for a transcribed meeting with no AI analysis yet
    (public.recent_transcribed_meeting): it has no meeting page (``meeting_id`` is
    null), no decision/question counts, and links to its ``video_url``.
    """
    meeting_id: Optional[int] = None
    title: Optional[str] = None
    jurisdiction: Optional[str] = None
    city: Optional[str] = None
    state_code: Optional[str] = None
    state: Optional[str] = None
    date: Optional[str] = None              # meeting_date coerced to ISO yyyy-mm-dd
    decision_count: int = 0
    question_count: int = 0
    has_decisions: bool = False
    video_id: Optional[str] = None
    analyzed: bool = True
    video_url: Optional[str] = None
    # Verbatim transcript passage, matched words in <mark>…</mark>, from the
    # meeting's curated topic/question link; null when there is none.
    evidence: Optional[str] = None
    # What the passage matched: a curated topic name or a policy question.
    evidence_label: Optional[str] = None
    # The recording at the passage's moment (YouTube t=); null when untimed.
    jump_url: Optional[str] = None
    # "openpublica" for a meeting from Open Publica (#2191): it links to
    # /meetings/openpublica/{openpublica_meeting_id} and credits openpublica_url.
    source: Optional[str] = None
    openpublica_meeting_id: Optional[str] = None
    openpublica_url: Optional[str] = None
    # Governing body that held the meeting (public.meeting_body_type, #2822); null
    # when the body is not known.
    body_type: Optional[str] = None
    body_type_label: Optional[str] = None


class BodyCount(BaseModel):
    """One body type that held meetings in a place, with its meeting count."""
    body_type: str
    body_type_label: str
    meetings: int


class MeetingBodiesResponse(BaseModel):
    """The bodies that held meetings in a place, most meetings first."""
    bodies: List[BodyCount]
    meetings_with_body: int
    meetings_total: int


class MeetingListPagination(BaseModel):
    """Pagination envelope for the flat meeting list."""
    total: int
    limit: int
    offset: int


class MeetingListResponse(BaseModel):
    """A flat, paginated page of meeting cards."""
    items: List[MeetingCard]
    pagination: MeetingListPagination


# Columns selected for each card. meeting_date is TEXT in the view; coerce it to a
# real date so the driver hands back a date object (NULL on a malformed string).
_CARD_COLS = """
    mb.event_meeting_id,
    mb.meeting_title,
    mb.jurisdiction_name,
    mb.city,
    mb.state_code,
    mb.state,
    CASE WHEN mb.meeting_date ~ '^\\d{4}-\\d{2}-\\d{2}'
         THEN substring(mb.meeting_date FROM 1 FOR 10)::date END AS meeting_date,
    mb.decision_count,
    mb.question_count,
    mb.video_id
"""

# Parsed meeting_date for ORDER BY. meeting_date is TEXT in the view and can hold
# 'unknown' / '' / other non-ISO values — sorting the raw column lexicographically
# puts 'unknown' *first* on DESC ('u' > '2'). Coerce to date and NULL the junk.
_MEETING_DATE_SORT = (
    "CASE WHEN mb.meeting_date ~ '^\\d{4}-\\d{2}-\\d{2}' "
    "THEN substring(mb.meeting_date FROM 1 FOR 10)::date END"
)

# Sort modes. `interesting` keeps meetings without a scored decision last, then
# falls back to recency; `decisions` leads with the busiest meetings.
_ORDER_BY = {
    "recent": f"{_MEETING_DATE_SORT} DESC NULLS LAST",
    "interesting": (
        "mb.top_interestingness_score DESC NULLS LAST, "
        f"{_MEETING_DATE_SORT} DESC NULLS LAST"
    ),
    "decisions": (
        "mb.decision_count DESC NULLS LAST, "
        f"{_MEETING_DATE_SORT} DESC NULLS LAST"
    ),
}


def _build_filters(
    topic_id: Optional[int],
    theme: Optional[str],
    question_id: Optional[str],
    state_code: Optional[str],
    city: Optional[str],
    q: Optional[str],
    body_type: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> tuple[str, List[Any]]:
    """
    Build the WHERE predicate + ordered params over ``meeting_browse mb``.

    Returns (where_sql, params). `where_sql` is a complete predicate ('TRUE' when
    unfiltered) and `params` are positional ($1, $2, ...) in clause order — the
    caller appends LIMIT / OFFSET (list endpoint) or nothing (count).
    """
    clauses: List[str] = []
    params: List[Any] = []
    idx = 1

    if topic_id is not None:
        # CivicSearch topic vocabulary — link_id is the topic_id stored as text.
        clauses.append(
            f"EXISTS (SELECT 1 FROM meeting_topic_link mtl "
            f"WHERE mtl.event_meeting_id = mb.event_meeting_id "
            f"AND mtl.link_type = 'civicsearch_topic' "
            f"AND mtl.link_id = ${idx}::text)"
        )
        params.append(str(topic_id))
        idx += 1

    if theme and theme.strip():
        # Fallback axis — canonical-theme slug stored verbatim in link_id.
        clauses.append(
            f"EXISTS (SELECT 1 FROM meeting_topic_link mtl "
            f"WHERE mtl.event_meeting_id = mb.event_meeting_id "
            f"AND mtl.link_type = 'canonical_theme' "
            f"AND mtl.link_id = ${idx})"
        )
        params.append(theme.strip())
        idx += 1

    if question_id and question_id.strip():
        clauses.append(
            f"EXISTS (SELECT 1 FROM meeting_question_link mql "
            f"WHERE mql.event_meeting_id = mb.event_meeting_id "
            f"AND mql.question_id = ${idx})"
        )
        params.append(question_id.strip())
        idx += 1

    if jurisdiction_id:
        # #4204: one government, by id; its state and city are already decided by it.
        clauses.append(f"mb.event_meeting_id IN ({place_meeting_ids_sql(f'${idx}')})")
        params.append(jurisdiction_id)
        idx += 1
        state_code = city = None

    if state_code:
        clauses.append(f"mb.state_code = ${idx}")
        params.append(state_code)
        idx += 1

    if city and city.strip():
        clauses.append(
            f"(mb.city ILIKE ${idx} OR mb.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{city.strip()}%")
        idx += 1

    if q and q.strip():
        clauses.append(
            f"(mb.meeting_title ILIKE ${idx} OR mb.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{q.strip()}%")
        idx += 1

    if body_type:
        clauses.append(
            f"EXISTS (SELECT 1 FROM meeting_body_type bt0 "
            f"WHERE bt0.video_id = mb.video_id AND bt0.body_type = ${idx})"
        )
        params.append(body_type)
        idx += 1

    where_sql = " AND ".join(clauses) if clauses else "TRUE"
    return where_sql, params


def _scope_filters(
    alias: str,
    state_code: Optional[str],
    city: Optional[str],
    q: Optional[str],
    start_idx: int = 1,
    jurisdiction_id: Optional[str] = None,
) -> tuple[List[str], List[Any]]:
    """
    The scope predicates (state / city / q) over a relation that carries
    meeting_title, jurisdiction_name, city and state_code — meeting_browse or
    recent_transcribed_meeting. Same semantics as _build_filters, so both legs of
    the recent union are filtered to exactly the same scope (the scope label).
    """
    clauses: List[str] = []
    params: List[Any] = []
    idx = start_idx
    if jurisdiction_id:
        # #4204: meeting_browse has no place id of its own; the other relations do.
        clauses.append(
            f"mb.event_meeting_id IN ({place_meeting_ids_sql(f'${idx}')})"
            if alias == "mb"
            else f"{alias}.jurisdiction_id = ${idx}"
        )
        params.append(jurisdiction_id)
        idx += 1
        state_code = city = None
    if state_code:
        clauses.append(f"{alias}.state_code = ${idx}")
        params.append(state_code)
        idx += 1
    if city and city.strip():
        clauses.append(
            f"({alias}.city ILIKE ${idx} OR {alias}.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{city.strip()}%")
        idx += 1
    if q and q.strip():
        clauses.append(
            f"({alias}.meeting_title ILIKE ${idx} OR {alias}.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{q.strip()}%")
        idx += 1
    return clauses, params


def _recent_union_sql(
    state_code: Optional[str], city: Optional[str], q: Optional[str],
    include_openpublica: bool = False,
    body_type: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> tuple[str, str, List[Any]]:
    """
    (count_sql, list_sql, params) for sort=recent with no content filter: analyzed
    meetings (meeting_browse) UNION recent transcribed-but-unanalyzed meetings
    (recent_transcribed_meeting), newest first. The list SQL takes LIMIT / OFFSET as
    the next two positional params. Both legs drop dates later than today (#472);
    the unanalyzed leg drops any video meeting_browse already serves.
    """
    mb_clauses, params = _scope_filters("mb", state_code, city, q, jurisdiction_id=jurisdiction_id)
    r_clauses, _ = _scope_filters("r", state_code, city, q, jurisdiction_id=jurisdiction_id)
    body_idx = len(params) + 1
    body_clause = f"bt.body_type = ${body_idx}"
    if body_type:
        params.append(body_type)
        mb_clauses.append(body_clause)
        r_clauses.append(body_clause)
    mb_where = " AND ".join(
        mb_clauses + [f"({_MEETING_DATE_SORT} IS NULL OR {_MEETING_DATE_SORT} <= current_date)"]
    )
    r_where = " AND ".join(
        r_clauses
        + [
            "r.meeting_date <= current_date",
            "NOT EXISTS (SELECT 1 FROM meeting_browse mb2 WHERE mb2.video_id = r.video_id)",
        ]
    )
    # #3637: meeting_body_type has 340k+ rows; when no body_type filter is active, deferring
    # the 1:1 lookup until after LIMIT (just like meeting_headline) avoids scanning the whole
    # table twice per request (once in count_sql and once before LIMIT in list_sql).
    mb_bt_join = "JOIN meeting_body_type bt ON bt.video_id = mb.video_id" if body_type else ""
    r_bt_join = "JOIN meeting_body_type bt ON bt.video_id = r.video_id" if body_type else ""
    bt_select = ", bt.body_type, bt.body_type_label" if body_type else ""
    union = f"""
        SELECT
            TRUE AS analyzed,
            {_CARD_COLS},
            NULL::text AS video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            NULL::text AS op_meeting_id,
            NULL::text AS op_url
            {bt_select}
        FROM meeting_browse mb
        {mb_bt_join}
        WHERE {mb_where}
        UNION ALL
        SELECT
            FALSE AS analyzed,
            NULL::bigint AS event_meeting_id,
            r.meeting_title,
            r.jurisdiction_name,
            r.city,
            r.state_code,
            r.state,
            r.meeting_date,
            0 AS decision_count,
            0 AS question_count,
            r.video_id,
            r.video_url,
            r.evidence,
            r.evidence_label,
            r.evidence_start_seconds,
            NULL::text AS op_meeting_id,
            NULL::text AS op_url
            {bt_select}
        FROM recent_transcribed_meeting r
        {r_bt_join}
        WHERE {r_where}
    """
    if include_openpublica:
        # Open Publica meetings for our places (#2191): never one we analysed or
        # already list as transcribed (same recording), never a future date.
        o_clauses, _ = _scope_filters("o", state_code, city, q, jurisdiction_id=jurisdiction_id)
        if body_type:
            o_clauses.append(body_clause)
        o_where = " AND ".join(
            o_clauses
            + [
                "o.jurisdiction_id IS NOT NULL",
                "NOT o.in_our_archive",
                "o.meeting_date <= current_date",
                "(o.video_id IS NULL OR NOT EXISTS (SELECT 1 FROM recent_transcribed_meeting r2 "
                "WHERE r2.video_id = o.video_id))",
            ]
        )
        o_bt_join = (
            """LEFT JOIN LATERAL (
                SELECT b.body_type, b.body_type_label FROM meeting_body_type b
                WHERE b.video_id = 'openpublica:' || o.meeting_id OR b.video_id = o.video_id
                ORDER BY (b.video_id = o.video_id)
                LIMIT 1
            ) bt ON TRUE"""
            if body_type
            else ""
        )
        union += f"""
        UNION ALL
        SELECT
            FALSE AS analyzed,
            NULL::bigint AS event_meeting_id,
            o.title AS meeting_title,
            o.jurisdiction_name,
            o.city,
            o.state_code,
            o.state_name AS state,
            o.meeting_date,
            0 AS decision_count,
            0 AS question_count,
            o.video_id,
            o.source_url AS video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            o.meeting_id AS op_meeting_id,
            o.openpublica_url AS op_url
            {bt_select}
        FROM (SELECT m.*, m.title AS meeting_title, m.jurisdiction_name AS city FROM meeting_openpublica m) o
        {o_bt_join}
        WHERE {o_where}
    """
    count_sql = f"SELECT COUNT(*) FROM ({union}) cards"
    n = len(params)
    if body_type:
        outer_bt_select = ""
        outer_bt_join = ""
    elif include_openpublica:
        outer_bt_select = ", bt.body_type, bt.body_type_label"
        outer_bt_join = """LEFT JOIN LATERAL (
            SELECT b.body_type, b.body_type_label FROM meeting_body_type b
            WHERE b.video_id = page.video_id
               OR (page.op_meeting_id IS NOT NULL AND b.video_id = 'openpublica:' || page.op_meeting_id)
            ORDER BY (b.video_id = page.video_id)
            LIMIT 1
        ) bt ON TRUE"""
    else:
        outer_bt_select = ", bt.body_type, bt.body_type_label"
        outer_bt_join = "LEFT JOIN meeting_body_type bt ON bt.video_id = page.video_id"
    list_sql = f"""
        SELECT page.*{outer_bt_select}, {HEADLINE_COLS}
        FROM (
            SELECT * FROM ({union}) cards
            ORDER BY cards.meeting_date DESC NULLS LAST, cards.analyzed DESC,
                     cards.event_meeting_id DESC NULLS LAST, cards.video_id,
                     cards.op_meeting_id
            LIMIT ${n + 1} OFFSET ${n + 2}
        ) page
        {outer_bt_join}
        {headline_join("page.video_id")}
        ORDER BY page.meeting_date DESC NULLS LAST, page.analyzed DESC,
                 page.event_meeting_id DESC NULLS LAST, page.video_id,
                 page.op_meeting_id
    """
    return count_sql, list_sql, params


def _iso_date(value: Any) -> Optional[str]:
    """Render a date/value as an ISO 'YYYY-MM-DD' string, or None."""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _body_fields(row: Any) -> dict[str, Any]:
    """body_type / body_type_label kwargs; None when the row has no body row."""
    keys = set(row.keys())
    return {
        "body_type": row["body_type"] if "body_type" in keys else None,
        "body_type_label": row["body_type_label"] if "body_type_label" in keys else None,
    }


def _build_card(row: Any) -> MeetingCard:
    """Shape one meeting_browse row (or a recent-union row) into a MeetingCard."""
    keys = set(row.keys())
    analyzed = bool(row["analyzed"]) if "analyzed" in keys else True
    if not analyzed:
        # Not yet analyzed: no meeting page and no counts exist — never invent them.
        video_url = row["video_url"]
        start = row["evidence_start_seconds"]
        op_id = row["op_meeting_id"] if "op_meeting_id" in keys else None
        evidence = row["evidence"]
        return MeetingCard(
            meeting_id=None,
            title=row["meeting_title"],
            jurisdiction=row["jurisdiction_name"],
            city=row["city"],
            state_code=row["state_code"],
            state=row["state"],
            date=_iso_date(row["meeting_date"]),
            decision_count=0,
            question_count=0,
            has_decisions=False,
            video_id=row["video_id"],
            analyzed=False,
            video_url=video_url,
            evidence=evidence,
            evidence_label=row["evidence_label"] if evidence else None,
            jump_url=(
                jump_url(video_url or "", float(start))
                if evidence and start is not None
                else None
            ),
            source="openpublica" if op_id else None,
            openpublica_meeting_id=op_id,
            openpublica_url=row["op_url"] if op_id else None,
            **_body_fields(row),
            **headline_fields(row),
        )
    decision_count = int(row["decision_count"] or 0)
    return MeetingCard(
        meeting_id=int(row["event_meeting_id"]),
        title=row["meeting_title"],
        jurisdiction=row["jurisdiction_name"],
        city=row["city"],
        state_code=row["state_code"],
        state=row["state"],
        date=_iso_date(row["meeting_date"]),
        decision_count=decision_count,
        question_count=int(row["question_count"] or 0),
        has_decisions=decision_count > 0,
        video_id=row["video_id"],
        analyzed=True,
        **_body_fields(row),
        **headline_fields(row),
    )


@router.get("/bodies", response_model=MeetingBodiesResponse)
async def list_meeting_bodies(
    state: str = Query(..., description="2-letter code or full state name (normalized)."),
    city: Optional[str] = Query(
        None, description="City name (ILIKE on jurisdiction_name, as GET /api/meetings).",
    ),
    jurisdiction_id: Optional[str] = Query(None, description="Exact jurisdiction id."),
) -> MeetingBodiesResponse:
    """
    The body types of the meetings search lists in a place, most meetings first (#2866).

    Counts the same meetings as ``/api/search?types=meetings`` with the same state and city
    (``count_events``): analysed meetings (``event_meeting``) plus transcript videos
    (``event_documents``) not already analysed, matched to the place the way search matches it
    (exact jurisdiction or city name), each looked up in public.meeting_body_type by video_id.
    So a body's count equals search's count for that ``body_type``, and a body none of whose
    meetings search can list is left out. ``meetings_total`` is every such meeting for the
    place; ``meetings_with_body`` those with a known body type. ``jurisdiction_id`` keeps only
    meetings whose body row names that jurisdiction. Empty ``bodies`` when the place has none.
    """
    state_code = normalize_state_input(state)
    params: List[Any] = [state_code]
    em_where = ["em.state_code = $1"]
    ed_where = ["ed.state_code = $1", "ed.video_id IS NOT NULL"]
    if city and city.strip():
        params.append(city.strip())
        i = len(params)
        em_where.append(f"(lower(em.jurisdiction_name) = lower(${i}) OR lower(em.city) = lower(${i}))")
        ed_where.append(f"(lower(ed.jurisdiction_name) = lower(${i}) OR lower(ed.city) = lower(${i}))")
    ed_where.append("NOT EXISTS (SELECT 1 FROM event_meeting em2 WHERE em2.video_id = ed.video_id)")
    bt_where = "TRUE"
    if jurisdiction_id and jurisdiction_id.strip():
        params.append(jurisdiction_id.strip())
        bt_where = f"bt.jurisdiction_id = ${len(params)}"
    sql = f"""
        WITH searchable AS (
            SELECT em.video_id FROM event_meeting em WHERE {" AND ".join(em_where)}
            UNION ALL
            SELECT DISTINCT ed.video_id FROM event_documents ed WHERE {" AND ".join(ed_where)}
        )
        SELECT bt.body_type, bt.body_type_label, COUNT(*)::int AS meetings
        FROM searchable s
        LEFT JOIN meeting_body_type bt ON bt.video_id = s.video_id
        WHERE {bt_where}
        GROUP BY bt.body_type, bt.body_type_label
        ORDER BY meetings DESC, bt.body_type_label
    """
    with tracer.start_as_current_span("meetings-bodies") as span:
        span.set_attribute("meetings.state_code", state_code or "")
        span.set_attribute("meetings.city", city or "")
        span.set_attribute("meetings.jurisdiction_id", jurisdiction_id or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("meetings-bodies.query"):
                    rows = await conn.fetch(sql, *params)
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Meeting bodies query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load meeting bodies")
    bodies = [
        BodyCount(
            body_type=r["body_type"],
            body_type_label=r["body_type_label"],
            meetings=int(r["meetings"]),
        )
        for r in rows
        if r["body_type"]
    ]
    return MeetingBodiesResponse(
        bodies=bodies,
        meetings_with_body=sum(b.meetings for b in bodies),
        meetings_total=sum(int(r["meetings"]) for r in rows),
    )


@router.get("", response_model=MeetingListResponse)
async def list_meetings(
    topic_id: Optional[int] = Query(
        None, description="CivicSearch topic id — keep only meetings linked to it "
                          "(public.meeting_topic_link, link_type=civicsearch_topic).",
    ),
    theme: Optional[str] = Query(
        None, description="Canonical-theme slug — fallback axis "
                          "(public.meeting_topic_link, link_type=canonical_theme).",
    ),
    question_id: Optional[str] = Query(
        None, description="Policy-question id — keep only meetings that "
                          "instantiate it (public.meeting_question_link).",
    ),
    state: Optional[str] = Query(
        None, description="2-letter code or full state name (normalized).",
    ),
    city: Optional[str] = Query(
        None, description="City name (ILIKE on city / jurisdiction_name).",
    ),
    jurisdiction_id: Optional[str] = Query(
        None, description="One government, by its exact id (#4204); state and city are then ignored.",
    ),
    q: Optional[str] = Query(
        None, description="Free-text filter (ILIKE) over meeting title / jurisdiction.",
    ),
    body_type: Optional[BodyType] = Query(
        None, description="Governing body type that held the meeting "
                          "(public.meeting_body_type), e.g. planning_zoning.",
    ),
    sort: str = Query(
        "recent",
        description="recent | interesting | decisions (default recent).",
    ),
    include_openpublica: bool = Query(
        False, description="sort=recent without a content filter: also list Open Publica "
                           "meetings for our places (#2191), source='openpublica'.",
    ),
    limit: int = Query(24, ge=1, le=100, description="Page size (1..100)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> MeetingListResponse:
    """
    Flat, paginated list of meeting cards (the meeting-grain browse list).

    Reads public.meeting_browse and renders each row as a MeetingCard. All filters
    are optional and query-time; `total` is a COUNT over the same filtered set
    (ignoring limit/offset).

    Example::

        GET /api/meetings?topic_id=51&state=MA&sort=recent&limit=24&offset=0
    """
    sort_key = (sort or "recent").lower()
    if sort_key not in _ORDER_BY:
        raise HTTPException(
            status_code=400,
            detail=f"sort must be one of {sorted(_ORDER_BY)} (got '{sort}')",
        )
    state_code = normalize_state_input(state)
    q = q.strip() if q and q.strip() else None
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None

    with tracer.start_as_current_span("meetings-list") as span:
        span.set_attribute("meetings.jurisdiction_id", place_id or "")
        span.set_attribute("meetings.sort", sort_key)
        span.set_attribute("meetings.state_code", state_code or "")
        span.set_attribute("meetings.city", city or "")
        span.set_attribute("meetings.q", q or "")
        span.set_attribute("meetings.topic_id", topic_id or 0)
        span.set_attribute("meetings.theme", theme or "")
        span.set_attribute("meetings.question_id", question_id or "")
        span.set_attribute("meetings.body_type", body_type or "")
        span.set_attribute("meetings.limit", limit)
        span.set_attribute("meetings.offset", offset)

        where_sql, params = _build_filters(
            topic_id, theme, question_id, state_code, city, q, body_type, place_id
        )
        # Recent, unfiltered-by-content pages also carry not-yet-analyzed meetings.
        include_unanalyzed = (
            sort_key == "recent"
            and topic_id is None
            and not (theme and theme.strip())
            and not (question_id and question_id.strip())
        )
        span.set_attribute("meetings.include_unanalyzed", include_unanalyzed)

        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("meetings-list.query") as qspan:
                    rows = None
                    if include_unanalyzed:
                        u_count, u_list, u_params = _recent_union_sql(
                            state_code, city, q, include_openpublica, body_type, place_id
                        )
                        try:
                            total = int(await conn.fetchval(u_count, *u_params) or 0)
                            rows = await conn.fetch(u_list, *u_params, limit, offset)
                        except asyncpg.exceptions.UndefinedTableError as e:
                            # recent_transcribed_meeting not deployed here yet:
                            # serve the analyzed meetings alone, as before.
                            logger.warning(
                                "recent_transcribed_meeting unavailable ({}); "
                                "serving analyzed meetings only", e,
                            )
                            rows = None
                    if rows is None:
                        if sort_key == "recent":
                            # Dates later than today are bad data (#472).
                            where_sql = (
                                f"({where_sql}) AND ({_MEETING_DATE_SORT} IS NULL "
                                f"OR {_MEETING_DATE_SORT} <= current_date)"
                            )
                        count_sql = (
                            f"SELECT COUNT(*) FROM meeting_browse mb WHERE {where_sql}"
                        )
                        total = int(await conn.fetchval(count_sql, *params) or 0)

                        limit_idx = len(params) + 1
                        offset_idx = len(params) + 2
                        list_sql = f"""
                            SELECT {_CARD_COLS}, bt.body_type, bt.body_type_label,
                                   {HEADLINE_COLS}
                            FROM meeting_browse mb
                            LEFT JOIN meeting_body_type bt ON bt.video_id = mb.video_id
                            {headline_join("mb.video_id")}
                            WHERE {where_sql}
                            ORDER BY {_ORDER_BY[sort_key]}, mb.event_meeting_id DESC
                            LIMIT ${limit_idx} OFFSET ${offset_idx}
                        """
                        rows = await conn.fetch(list_sql, *params, limit, offset)
                    qspan.set_attribute("meetings.total", total)
                    qspan.set_attribute("meetings.row_count", len(rows))
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Meetings list query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load meetings")

        items = [_build_card(r) for r in rows]
        span.set_attribute("meetings.card_count", len(items))
        logger.info(
            "🗂️ Meetings list -> {}/{} cards (sort={}, topic={}, state={}, city={})",
            len(items), total, sort_key, topic_id, state_code, city,
        )

        return await redact_response(MeetingListResponse(
            items=items,
            pagination=MeetingListPagination(
                total=total, limit=limit, offset=offset
            ),
        ), TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)
