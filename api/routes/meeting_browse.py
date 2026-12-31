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
- topic       -> the short list of topics (#5566, api/decision_topics.py): meetings with a
                 decision whose primary_theme belongs to it. The card then leads with
                 that decision, so its label is always the topic asked for.
- decided     -> meetings with a decision the card can lead with (#5566), and no others
- split       -> the same, where a No vote on it is on record; the card leads with that decision
- has_decisions -> /meetings' past meetings (#5596): the meetings `decided` keeps, so its total is Home's. With
                 theme, that decision is on the theme, and the card leads with it. Each card's
                 decision_count is the number the meeting's own page lists (`_add_held_counts`).
- split_vote  -> `split` by the name /meetings gives it
- since       -> meetings held on that day or later; a meeting with no date is left out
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

GET /api/meetings/topics lists the topics Home offers as buttons (#5566): every topic of
the short list that a decision in the same scope belongs to, in the list's own order.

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

A place's own list (#4605): with ``jurisdiction_id`` (and sort=recent, no content
filter) two more legs join, so a place whose meetings we hold shows them:
- public.place_transcribed_meeting: transcribed, not-yet-analyzed meetings dated
  2025-01-01 or later, built like recent_transcribed_meeting (no transcript text, no
  evidence). A video recent_transcribed_meeting or meeting_browse already serves is
  never repeated. Cards look like the recent not-yet-analyzed ones.
- public.place_platform_meeting: meetings read from meeting platforms (CivicPlus,
  CivicClerk, Granicus, Legistar, Swagit...) dated 2025-01-01 or later, already
  deduplicated in dbt against the transcribed and analyzed meetings of the same place
  and date. Each card has ``source: "platform"``, ``record_label`` (Agenda, Minutes,
  Video, or two or three of them joined), ``platform_label`` and ``source_url`` (the
  meeting's page on the government's platform), never a transcript, an analysis or
  counts. With include_openpublica, a platform meeting judged the same as a listed
  Open Publica meeting is left out.
Neither leg feeds a trend: recorded_meeting_year and every share are built in dbt from
their own sources. If either table is missing, the list is served without both.

Patterns mirror decision_browse.py: asyncpg pool via get_db_pool(), an
OpenTelemetry span around the query work, and the wire-format rule (the meeting
`date` is serialized as an ISO 'YYYY-MM-DD' string or null). meeting_date is TEXT
in the view, so it is coerced to a real date in SQL (``mb.meeting_date::date``,
NULL on a malformed value) and rendered ISO in Python.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from typing import Any, List, Literal, Optional

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe, safe_sql
from api.routes.data_centers import jump_url
from api.routes.search_postgres import get_db_pool, normalize_state_input
from api.decision_themes import theme_of, wordings_for
from api.decision_topics import DECISION_TOPICS, themes_for, topic_by_slug, topic_of
from api.place_scope import clean_place_id, place_meeting_ids_sql
from api.headline import HEADLINE_COLS, HeadlineFields, headline_fields, headline_join
from api.privacy_redaction import DECISION_JSON_FIELDS, TEXT_FIELDS, redact_response

router = APIRouter(prefix="/meetings", tags=["meetings"])

tracer = trace.get_tracer(__name__)


BodyType = Literal[
    "council", "county_commission", "school_board", "planning_zoning", "committee",
    "board_of_health", "parks_recreation", "housing_authority", "other_board",
]


class LeadDecision(BaseModel):
    """The one decision a meeting's card leads with (``_add_lead_decisions``)."""

    event_decision_id: str
    # Named so the privacy pass (TEXT_FIELDS) shortens residents' names in it.
    decision_headline: str
    decision_statement: str | None = None
    outcome: str | None = None
    primary_theme: str | None = None
    yes: int | None = None
    no: int | None = None
    # "split_vote" (a No vote is recorded) or "both_sides" (a view against is recorded); null when neither is.
    reason: str | None = None
    # The topic primary_theme belongs to, in plain words ("Housing and zoning", api/decision_topics.py); null when none.
    topic_label: str | None = None
    # The one of the 18 themes (api/decision_themes.py) primary_theme belongs to, by the slug ?theme= takes; null when none.
    theme: str | None = None
    # The second in the meeting's recording where the decision comes up (public.decision_clip); null when not known.
    start_seconds: int | None = None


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
    # The id of the meeting's place in `public.jurisdictions` (#5479): what `/jurisdiction/{id}` and a follow use.
    # Served only when that table holds the place and the card's own state and place name agree with it; else null.
    jurisdiction_id: Optional[str] = None
    # That place's name as a follow of it is listed, for a Follow button: it says what is followed, which may not be
    # the card's wording.
    jurisdiction_place_name: Optional[str] = None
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
    # A meeting read from a meeting platform (source="platform", #4605): what records
    # it links to ("Agenda and minutes"), the platform's name, and the meeting's page
    # there (source_url). Never transcribed or analyzed: no counts. Its own page is for a Vimeo recording (#5915).
    platform_meeting_id: str | None = None
    platform: str | None = None
    platform_label: str | None = None
    record_label: str | None = None
    source_url: str | None = None
    agenda_url: str | None = None
    minutes_url: str | None = None
    # Up to three items of its agenda, in the agenda's own words (#5814); empty when we have none.
    agenda_items: list[str] = Field(default_factory=list)
    # Governing body that held the meeting (public.meeting_body_type, #2822); null
    # when the body is not known.
    body_type: Optional[str] = None
    body_type_label: Optional[str] = None
    # The stored AI summary and the decision to lead with; analyzed meetings only.
    meeting_summary: str | None = None
    lead_decision: LeadDecision | None = None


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


class MeetingTopic(BaseModel):
    """One topic of the short list: the ``topic`` filter's value and its plain name."""
    slug: str
    label: str


class MeetingTopicsResponse(BaseModel):
    """The topics decisions on record belong to, in the list's own order (it is no ranking)."""
    topics: List[MeetingTopic]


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
# falls back to recency; `decisions` leads with the busiest meetings. `places` (#5566)
# lists the newest meeting of every place, newest first, then each place's second
# newest: by date alone, the first screen of the country is two towns we read weekly.
_ORDER_BY = {
    "recent": f"{_MEETING_DATE_SORT} DESC NULLS LAST",
    "places": (
        "row_number() OVER (PARTITION BY mb.state_code, coalesce(mb.jurisdiction_name, mb.city) "
        f"ORDER BY {_MEETING_DATE_SORT} DESC NULLS LAST, mb.event_meeting_id DESC), "
        f"{_MEETING_DATE_SORT} DESC NULLS LAST"
    ),
    "interesting": (
        "mb.top_interestingness_score DESC NULLS LAST, "
        f"{_MEETING_DATE_SORT} DESC NULLS LAST"
    ),
    "decisions": (
        "mb.decision_count DESC NULLS LAST, "
        f"{_MEETING_DATE_SORT} DESC NULLS LAST"
    ),
}


# A decision a card can lead with: it has a headline, it isn't a vote on the meeting's own agenda or minutes, and a
# government made it. A town's channel also carries church services, ball games and history talks, and our reading filed a
# few as decisions ("Sermon delivered"): they never stand on a card marked Public meeting (AGENTS.md, places of worship).
_CAN_LEAD = r"""x.headline IS NOT NULL
          AND x.headline !~* '\y(agenda|minutes|adjourn|adjournment|call to order|roll call)\y'
          AND coalesce(x.primary_theme, '') !~* '^\s*(theology|religion|church history|military history|sports|sports competition)\s*$'
          AND coalesce(x.outcome, '') !~* '\ysermon\y'"""

# A No vote is on record for it.
_SPLIT_VOTE = "x.vote_tally->>'no' ~ '^[1-9]'"

_THEMES_SQL = "SELECT DISTINCT primary_theme FROM event_decision WHERE primary_theme IS NOT NULL"

# The themes of the decisions the meetings of one scope can lead with: {where} is the list's own filter over ``mb``.
_SCOPE_THEMES_SQL = """
    SELECT DISTINCT x.primary_theme
    FROM meeting_browse mb
    JOIN event_decision x ON x.c1_event_id = mb.c1_event_id
    WHERE x.primary_theme IS NOT NULL AND {can_lead} AND {where}
"""


def _build_filters(
    topic_id: Optional[int],
    theme: Optional[str],
    question_id: Optional[str],
    state_code: Optional[str],
    city: Optional[str],
    q: Optional[str],
    body_type: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    themes: Optional[List[str]] = None,
    decided: bool = False,
    split: bool = False,
    since: Optional[date] = None,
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

    if themes is not None or decided or split:
        # #5566: one decision the card can lead with that is on the topic asked for and, for `split`, has a No vote.
        one = f"x.c1_event_id = mb.c1_event_id AND {_CAN_LEAD}"
        if split:
            one += f" AND {_SPLIT_VOTE}"
        if themes is not None:
            one += f" AND x.primary_theme = ANY(${idx}::text[])"
            params.append(themes)
            idx += 1
        clauses.append(f"EXISTS (SELECT 1 FROM event_decision x WHERE {one})")

    if since:
        clauses.append(f"{_MEETING_DATE_SORT} >= ${idx}::date")
        params.append(since)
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


# Columns every leg of the recent union carries for a platform meeting (#4605); null
# on the other legs. pf_body_type / pf_body_type_label are the platform meeting's own
# body (place_platform_meeting has no video_id for the meeting_body_type lookup).
# A platform meeting's name: its board's when the title is only a file's ("Agenda").
_PF_TITLE = """CASE WHEN lower(btrim(p.meeting_title)) IN ('agenda', 'minutes', 'agenda and minutes')
                 THEN COALESCE(p.body_name, p.meeting_title) ELSE p.meeting_title END"""

_PF_COLS = (
    "pf_id", "pf_platform", "pf_platform_label", "pf_record_label", "pf_source_url",
    "pf_agenda_url", "pf_minutes_url", "pf_body_type", "pf_body_type_label",
)
_PF_NULLS = ",\n            ".join([*(f"NULL::text AS {c}" for c in _PF_COLS), "NULL::text AS pf_agenda_items"])

# The tables of a place's own list (#4605); a missing one serves the list without both.
PLACE_LEG_TABLES = ("place_transcribed_meeting", "place_platform_meeting")


def _recent_union_sql(
    state_code: Optional[str], city: Optional[str], q: Optional[str],
    include_openpublica: bool = False,
    body_type: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    include_place_legs: bool = True,
    since: Optional[date] = None,
) -> tuple[str, str, List[Any]]:
    """
    (count_sql, list_sql, params) for sort=recent with no content filter: analyzed
    meetings (meeting_browse) UNION recent transcribed-but-unanalyzed meetings
    (recent_transcribed_meeting), newest first. The list SQL takes LIMIT / OFFSET as
    the next two positional params. Both legs drop dates later than today (#472);
    the unanalyzed leg drops any video meeting_browse already serves.

    A place's own list (``jurisdiction_id`` set and ``include_place_legs``, #4605)
    adds the transcribed meetings from 2025 on (place_transcribed_meeting, minus any
    video the other legs serve) and the meetings read from meeting platforms
    (place_platform_meeting, deduplicated in dbt).
    """
    mb_clauses, params = _scope_filters("mb", state_code, city, q, jurisdiction_id=jurisdiction_id)
    r_clauses, _ = _scope_filters("r", state_code, city, q, jurisdiction_id=jurisdiction_id)
    place_legs = bool(jurisdiction_id) and include_place_legs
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
    # meeting_browse has no place id; its recording's meeting_body_type row does (#5479).
    mb_place_id = "bt.jurisdiction_id" if body_type else "NULL::text"
    union = f"""
        SELECT
            TRUE AS analyzed,
            {_CARD_COLS},
            NULL::text AS video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            NULL::text AS op_meeting_id,
            NULL::text AS op_url,
            {mb_place_id} AS jurisdiction_id,
            {_PF_NULLS}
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
            NULL::text AS op_url,
            r.jurisdiction_id,
            {_PF_NULLS}
            {bt_select}
        FROM recent_transcribed_meeting r
        {r_bt_join}
        WHERE {r_where}
    """
    if place_legs:
        # Transcribed meetings from 2025 on (#4605): never a video the recent or the
        # analyzed leg already lists.
        h_clauses, _ = _scope_filters("h", state_code, city, q, jurisdiction_id=jurisdiction_id)
        if body_type:
            h_clauses.append(body_clause)
        h_where = " AND ".join(
            h_clauses
            + [
                "h.meeting_date <= current_date",
                "NOT EXISTS (SELECT 1 FROM recent_transcribed_meeting r3 WHERE r3.video_id = h.video_id)",
                "NOT EXISTS (SELECT 1 FROM meeting_browse mb3 WHERE mb3.video_id = h.video_id)",
            ]
        )
        h_bt_join = "JOIN meeting_body_type bt ON bt.video_id = h.video_id" if body_type else ""
        # Meetings read from meeting platforms (#4605): deduplicated in dbt against the
        # transcribed and analyzed meetings of the place; their body is their own.
        p_clauses, _ = _scope_filters("p", state_code, city, q, jurisdiction_id=jurisdiction_id)
        if body_type:
            p_clauses.append(f"p.body_type = ${body_idx}")
        p_where = " AND ".join(
            p_clauses
            # A platform's own words are a third party's: unsafe ones are never listed or counted (#5716).
            + ["p.meeting_date <= current_date", safe_sql("p.meeting_title", "p.body_name")]
            + (["p.openpublica_meeting_id IS NULL"] if include_openpublica else [])
        )
        p_bt_select = ", p.body_type, p.body_type_label" if body_type else ""
        union += f"""
        UNION ALL
        SELECT
            FALSE AS analyzed,
            NULL::bigint AS event_meeting_id,
            h.meeting_title,
            h.jurisdiction_name,
            h.city,
            h.state_code,
            h.state,
            h.meeting_date,
            0 AS decision_count,
            0 AS question_count,
            h.video_id,
            h.video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            NULL::text AS op_meeting_id,
            NULL::text AS op_url,
            h.jurisdiction_id,
            {_PF_NULLS}
            {bt_select}
        FROM place_transcribed_meeting h
        {h_bt_join}
        WHERE {h_where}
        UNION ALL
        SELECT
            FALSE AS analyzed,
            NULL::bigint AS event_meeting_id,
            {_PF_TITLE} AS meeting_title,
            p.jurisdiction_name,
            NULL::text AS city,
            p.state_code,
            p.state,
            p.meeting_date,
            0 AS decision_count,
            0 AS question_count,
            NULL::text AS video_id,
            p.video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            NULL::text AS op_meeting_id,
            NULL::text AS op_url,
            p.jurisdiction_id,
            p.platform_meeting_id AS pf_id,
            p.platform AS pf_platform,
            p.platform_label AS pf_platform_label,
            p.record_label AS pf_record_label,
            p.source_url AS pf_source_url,
            p.agenda_url AS pf_agenda_url,
            p.minutes_url AS pf_minutes_url,
            p.body_type AS pf_body_type,
            p.body_type_label AS pf_body_type_label,
            -- From the whole row, so a database published before the column (#5814) still answers.
            to_jsonb(p) ->> 'agenda_items' AS pf_agenda_items
            {p_bt_select}
        FROM place_platform_meeting p
        WHERE {p_where}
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
                "o.held_on <= current_date",
                "(o.video_id IS NULL OR NOT EXISTS (SELECT 1 FROM recent_transcribed_meeting r2 "
                "WHERE r2.video_id = o.video_id))",
            ]
            + (
                [
                    (
                        "(o.video_id IS NULL OR NOT EXISTS (SELECT 1 FROM place_transcribed_meeting h2 "
                        "WHERE h2.video_id = o.video_id))"
                    )
                ]
                if place_legs
                else []
            )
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
            o.held_on AS meeting_date,
            0 AS decision_count,
            0 AS question_count,
            o.video_id,
            o.source_url AS video_url,
            NULL::text AS evidence,
            NULL::text AS evidence_label,
            NULL::numeric AS evidence_start_seconds,
            o.meeting_id AS op_meeting_id,
            o.openpublica_url AS op_url,
            o.jurisdiction_id,
            {_PF_NULLS}
            {bt_select}
        FROM (SELECT m.*, m.title AS meeting_title, m.jurisdiction_name AS city,
                     -- #5709: the meeting's day on every copy, else Open Publica's corrected date.
                     COALESCE(k.meeting_date, m.meeting_date) AS held_on
              FROM meeting_openpublica m
              LEFT JOIN meeting_source_map k ON k.source_id = 'openpublica:' || m.meeting_id) o
        {o_bt_join}
        WHERE {o_where}
    """
    if since:
        params.append(since)
        union = f"SELECT * FROM ({union}) held WHERE held.meeting_date >= ${len(params)}::date"
    count_sql = f"SELECT COUNT(*) FROM ({union}) cards"
    n = len(params)
    if body_type:
        outer_bt_select = ""
        outer_bt_join = ""
    elif include_openpublica:
        outer_bt_select = ", bt.body_type, bt.body_type_label, bt.jurisdiction_id AS bt_jurisdiction_id"
        outer_bt_join = """LEFT JOIN LATERAL (
            SELECT b.body_type, b.body_type_label, b.jurisdiction_id FROM meeting_body_type b
            WHERE b.video_id = page.video_id
               OR (page.op_meeting_id IS NOT NULL AND b.video_id = 'openpublica:' || page.op_meeting_id)
            ORDER BY (b.video_id = page.video_id)
            LIMIT 1
        ) bt ON TRUE"""
    else:
        outer_bt_select = ", bt.body_type, bt.body_type_label, bt.jurisdiction_id AS bt_jurisdiction_id"
        outer_bt_join = "LEFT JOIN meeting_body_type bt ON bt.video_id = page.video_id"
    list_sql = f"""
        SELECT page.*{outer_bt_select}, {HEADLINE_COLS}
        FROM (
            SELECT * FROM ({union}) cards
            ORDER BY cards.meeting_date DESC NULLS LAST, cards.analyzed DESC,
                     cards.event_meeting_id DESC NULLS LAST, cards.video_id,
                     cards.op_meeting_id, cards.pf_id
            LIMIT ${n + 1} OFFSET ${n + 2}
        ) page
        {outer_bt_join}
        {headline_join("page.video_id")}
        ORDER BY page.meeting_date DESC NULLS LAST, page.analyzed DESC,
                 page.event_meeting_id DESC NULLS LAST, page.video_id,
                 page.op_meeting_id, page.pf_id
    """
    return count_sql, list_sql, params


# A decision with a recorded No vote leads, then one with a recorded view against; otherwise the meeting's first.
# Votes on its own agenda and minutes never lead. Time spent per decision isn't recorded, so it isn't ranked.
# $2: the wordings of the topic asked for (#5566), so the card leads with that decision; null for any.
_LEAD_DECISION_SQL = f"""
    SELECT em.event_meeting_id, em.meeting_summary, d.*
    FROM event_meeting em
    LEFT JOIN LATERAL (
        SELECT x.event_decision_id, x.headline AS decision_headline, x.decision_statement, x.outcome, x.primary_theme,
               CASE WHEN x.vote_tally->>'yes' ~ '^[0-9]+$' THEN (x.vote_tally->>'yes')::int END AS yes,
               CASE WHEN x.vote_tally->>'no' ~ '^[0-9]+$' THEN (x.vote_tally->>'no')::int END AS no,
               CASE WHEN jsonb_typeof(x.competing_views->'counter_views') = 'array'
                    THEN jsonb_array_length(x.competing_views->'counter_views') ELSE 0 END AS against
        FROM event_decision x
        WHERE x.c1_event_id = em.c1_event_id
          AND {_CAN_LEAD}
          AND ($2::text[] IS NULL OR x.primary_theme = ANY($2::text[]))
        ORDER BY (CASE WHEN {_SPLIT_VOTE} THEN 1 ELSE 0 END) DESC,
                 against DESC, x.decision_id, x.event_decision_id
        LIMIT 1
    ) d ON TRUE
    WHERE em.event_meeting_id = ANY($1::int[])
"""


async def _add_lead_decisions(conn: Any, cards: list[MeetingCard], themes: list[str] | None = None) -> None:
    """Fill ``meeting_summary`` and ``lead_decision`` on the page's analyzed meetings, in one query."""
    by_id = {c.meeting_id: c for c in cards if c.meeting_id is not None}
    if not by_id:
        return
    for row in await conn.fetch(_LEAD_DECISION_SQL, list(by_id), themes):
        card = by_id[row["event_meeting_id"]]
        card.meeting_summary = row["meeting_summary"]
        if not row["event_decision_id"]:
            continue
        reason = "split_vote" if row["no"] else "both_sides" if row["against"] else None
        topic = topic_of(row["primary_theme"])
        theme = theme_of(row["primary_theme"])
        card.lead_decision = LeadDecision(
            reason=reason,
            topic_label=topic.label if topic else None,
            theme=theme.slug if theme else None,
            **{k: row[k] for k in (
                "event_decision_id", "decision_headline", "decision_statement", "outcome", "primary_theme", "yes", "no")},
        )


# The decisions the meeting's own page lists (api/routes/meetings.py). meeting_browse.decision_count is worked out earlier,
# so it can be lower, or 0 for a meeting read since.
_HELD_SQL = """
    SELECT em.event_meeting_id, count(*)::int AS held
    FROM event_meeting em
    JOIN event_decision x ON x.c1_event_id = em.c1_event_id
    WHERE em.event_meeting_id = ANY($1::int[])
    GROUP BY em.event_meeting_id
"""


async def _add_held_counts(conn: Any, cards: list[MeetingCard]) -> None:
    """Give each card the number of decisions its own page shows (#5596)."""
    by_id = {c.meeting_id: c for c in cards if c.meeting_id is not None}
    if not by_id:
        return
    for row in await conn.fetch(_HELD_SQL, list(by_id)):
        card = by_id[row["event_meeting_id"]]
        card.decision_count, card.has_decisions = row["held"], row["held"] > 0


_MOMENTS_SQL = """
    SELECT event_decision_id, video_id, window_start_seconds
    FROM decision_clip
    WHERE event_decision_id = ANY($1::text[])
"""


async def _add_moments(conn: Any, cards: list[MeetingCard]) -> None:
    """Fill ``lead_decision.start_seconds`` where we hold the moment (#5566): the same clip Reels plays.

    Only a clip of the card's own recording counts: a second of another video is not a moment in this one.
    """
    by_id = {c.lead_decision.event_decision_id: c for c in cards if c.lead_decision and c.video_id}
    if not by_id:
        return
    for row in await conn.fetch(_MOMENTS_SQL, list(by_id)):
        card = by_id.get(row["event_decision_id"])
        if card and card.lead_decision and row["video_id"] == card.video_id and row["window_start_seconds"] is not None:
            card.lead_decision.start_seconds = int(row["window_start_seconds"])


_PLACE_SQL = """
    SELECT jurisdiction_id, name, display_name, state_code
    FROM jurisdictions
    WHERE jurisdiction_id = ANY($1::text[])
"""


# A Census-style record adds the legal class in lower case ("Bedford town", "Garden City city"); a capital letter is
# part of the name ("Kansas City"). Only the lower-case word comes off. "County" and "Township" never do: a county or
# township is another government than the city of the same name.
_CLASS_WORD_RE = re.compile(r"\s+(city|town|village|borough|municipality|CDP)$")
_CLASS_OF_RE = re.compile(r"^(city|town|village|borough) of\s+", re.IGNORECASE)
_COUNTY_OF_RE = re.compile(r"^county of\s+", re.IGNORECASE)
_SHORT_WORDS = {"st": "saint", "st.": "saint", "ft": "fort", "ft.": "fort", "mt": "mount", "mt.": "mount"}


def _plain_name(name: str) -> str:
    """A name for comparing: lower case, accents dropped, spaces squeezed, "St." read as "Saint"."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return " ".join(_SHORT_WORDS.get(word, word) for word in text.split())


def _name_forms(name: Optional[str]) -> set[str]:
    """The ways one place name may be written: as given, and without a Census class word or a leading "City of".

    "Garden City city" and "City of Garden City" are both also "garden city". A name with no capital letter can't
    show which word is the class, so nothing comes off it.
    """
    raw = " ".join((name or "").split())
    if not raw:
        return set()
    forms = {_plain_name(raw)}
    if raw != raw.lower():
        forms.add(_plain_name(_CLASS_WORD_RE.sub("", raw)))
    forms.add(_plain_name(_CLASS_OF_RE.sub("", raw)))
    if _COUNTY_OF_RE.match(raw):
        forms.add(_plain_name(_COUNTY_OF_RE.sub("", raw) + " county"))
    return forms - {""}


def _place_forms(place: Any) -> set[str]:
    """Every way the place's own row names it: its name, its display name, and that name before a bracket."""
    shown = place["display_name"] or ""
    return _name_forms(place["name"]) | _name_forms(shown) | _name_forms(shown.split(" (")[0])


_LINKED_PLACE_SQL = """
    SELECT event_meeting_id, jurisdiction_id
    FROM event_meeting_jurisdiction
    WHERE event_meeting_id = ANY($1::int[]) AND jurisdiction_id IS NOT NULL
"""


async def _add_linked_places(conn: Any, cards: list[MeetingCard]) -> None:
    """Give an analyzed card with no place id the one its meeting is linked to (#5566), to be checked like any other.

    The list takes the id from the meeting's body type, which the newest meetings don't have yet, so their town had no link.
    """
    missing = {c.meeting_id: c for c in cards if c.meeting_id is not None and not c.jurisdiction_id}
    if not missing:
        return
    for row in await conn.fetch(_LINKED_PLACE_SQL, list(missing)):
        missing[row["event_meeting_id"]].jurisdiction_id = row["jurisdiction_id"]


async def _vouch_places(conn: Any, cards: list[MeetingCard]) -> None:
    """Keep a card's place id only when it is safe to follow (#5479), in one query for the page.

    A reader follows a place by this id, so it is served only when ``public.jurisdictions`` holds the place and the
    card does not say otherwise: where the card has a state, the place is in it (a meeting linked to a town of the same
    name in another state loses its id), and where the card names a government, or failing that a city, the name is
    the place's (a "South Burlington" meeting linked to Burlington loses its id, and so does a "Jackson County" meeting
    linked to the city of Jackson). The id is the record's own, never found by a name; the names only take an id
    away. ``jurisdiction_place_name`` is the name a follow of the place is listed under (``api/routes/follows.py``).
    """
    ids = sorted({c.jurisdiction_id for c in cards if c.jurisdiction_id})
    places = {r["jurisdiction_id"]: r for r in await conn.fetch(_PLACE_SQL, ids)} if ids else {}
    for card in cards:
        place = places.get(card.jurisdiction_id) if card.jurisdiction_id else None
        name = ((place["display_name"] or place["name"] or "") if place else "").strip()
        state = (place["state_code"] or "").upper() if place else ""
        card_names = _name_forms(card.jurisdiction) or _name_forms(card.city)
        other_state = bool(card.state_code) and state != card.state_code.upper()
        other_name = bool(card_names) and not (card_names & _place_forms(place)) if place else False
        if not name or other_state or other_name:
            card.jurisdiction_id = None
            continue
        card.jurisdiction_place_name = name


def _iso_date(value: Any) -> Optional[str]:
    """Render a date/value as an ISO 'YYYY-MM-DD' string, or None."""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _body_fields(row: Any) -> dict[str, Any]:
    """body_type / body_type_label kwargs; None when the row has no body row.

    A platform meeting (#4605) carries its own body (pf_body_type), as it has no video
    for the meeting_body_type lookup.
    """
    keys = set(row.keys())
    body_type = row["body_type"] if "body_type" in keys else None
    label = row["body_type_label"] if "body_type_label" in keys else None
    if body_type is None and "pf_body_type" in keys and row["pf_body_type"]:
        body_type, label = row["pf_body_type"], row["pf_body_type_label"]
    return {"body_type": body_type, "body_type_label": label}


def _place_id(row: Any, column: str = "jurisdiction_id") -> str | None:
    """The row's place id, or None; never worked out from a name (#5479)."""
    return (row[column] or None) if column in set(row.keys()) else None


def _agenda_items(raw: str | None) -> list[str]:
    """The items to serve (#5814): the picker passed them through the privacy filter; unsafe words are checked here."""
    return [item for item in json.loads(raw or "null") or [] if not is_unsafe(item)]


def _platform_card(row: Any) -> MeetingCard:
    """A meeting read from a meeting platform (#4605): its records and its source page, nothing more.

    Never a transcript, an analysis or counts: no meeting page, no video_id, no
    evidence. The card links to ``source_url``, the meeting's page on the platform.
    """
    return MeetingCard(
        meeting_id=None,
        title=row["meeting_title"],
        jurisdiction=row["jurisdiction_name"],
        city=row["city"],
        state_code=row["state_code"],
        state=row["state"],
        jurisdiction_id=_place_id(row),
        date=_iso_date(row["meeting_date"]),
        decision_count=0,
        question_count=0,
        has_decisions=False,
        video_id=None,
        analyzed=False,
        video_url=row["video_url"],
        source="platform",
        platform_meeting_id=row["pf_id"],
        platform=row["pf_platform"],
        platform_label=row["pf_platform_label"],
        record_label=row["pf_record_label"],
        source_url=row["pf_source_url"],
        agenda_url=row["pf_agenda_url"],
        minutes_url=row["pf_minutes_url"],
        agenda_items=_agenda_items(row["pf_agenda_items"]),
        **_body_fields(row),
    )


def _build_card(row: Any) -> MeetingCard:
    """Shape one meeting_browse row (or a recent-union row) into a MeetingCard."""
    keys = set(row.keys())
    analyzed = bool(row["analyzed"]) if "analyzed" in keys else True
    if "pf_id" in keys and row["pf_id"]:
        return _platform_card(row)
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
            jurisdiction_id=_place_id(row),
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
        jurisdiction_id=_place_id(row) or _place_id(row, "bt_jurisdiction_id"),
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


@router.get("/topics", response_model=MeetingTopicsResponse)
async def list_meeting_topics(
    state: str | None = Query(None, description="2-letter code or full state name (normalized)."),
    city: str | None = Query(None, description="City name, as GET /api/meetings reads it."),
    jurisdiction_id: str | None = Query(None, description="One government, by its exact id; state and city are then ignored."),
) -> MeetingTopicsResponse:
    """
    The topics the ``topic`` filter of ``GET /api/meetings`` takes (#5566), in the short list's own order.

    A topic no decision in the scope belongs to is left out, so a button never opens an empty list.

    Example:
        GET /api/meetings/topics?jurisdiction_id=tuscaloosa_0177256
    """
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    where, params = _build_filters(None, None, None, normalize_state_input(state), city, None, None, place_id)
    with tracer.start_as_current_span("meetings-topics") as span:
        span.set_attribute("meetings.jurisdiction_id", place_id or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SCOPE_THEMES_SQL.format(can_lead=_CAN_LEAD, where=where), *params)
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Meeting topics query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to load the topics") from None
        held = {topic.slug for r in rows if (topic := topic_of(r["primary_theme"]))}
        span.set_attribute("meetings.topics", len(held))
        return MeetingTopicsResponse(
            topics=[MeetingTopic(slug=t.slug, label=t.label) for t in DECISION_TOPICS if t.slug in held]
        )


# One row of the place list's platform leg (#4605), by its key. The title and date rules are the list's own.
_PLATFORM_MEETING_SQL = f"""
    SELECT {_PF_TITLE} AS meeting_title, p.jurisdiction_name, NULL::text AS city, p.state_code, p.state, p.meeting_date,
           p.video_url, p.jurisdiction_id,
           p.platform_meeting_id AS pf_id,
           p.platform AS pf_platform,
           p.platform_label AS pf_platform_label,
           p.record_label AS pf_record_label,
           p.source_url AS pf_source_url,
           p.agenda_url AS pf_agenda_url,
           p.minutes_url AS pf_minutes_url,
           p.body_type AS pf_body_type,
           p.body_type_label AS pf_body_type_label,
           to_jsonb(p) ->> 'agenda_items' AS pf_agenda_items
    FROM place_platform_meeting p
    WHERE p.platform_meeting_id = $1 AND p.meeting_date <= current_date
      AND {safe_sql("p.meeting_title", "p.body_name")}
"""


@router.get("/platform/{platform_meeting_id}", response_model=MeetingCard)
async def get_platform_meeting(
    platform_meeting_id: str = Path(..., min_length=1, max_length=64, description="platform_meeting_id of a card."),
) -> MeetingCard:
    """
    One meeting read from a meeting platform (#5915), as its card in ``GET /api/meetings`` has it.

    Its own page plays a Vimeo recording. Nothing here is transcribed or analyzed. 404 when we hold no such meeting.
    """
    with tracer.start_as_current_span("meetings-platform-detail") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_PLATFORM_MEETING_SQL, platform_meeting_id)
                cards = [_platform_card(r) for r in rows]
                try:
                    await _vouch_places(conn, cards)
                except Exception as e:  # noqa: BLE001 — an extra must never fail the page, as in the list
                    span.record_exception(e)
                    logger.warning("Place id not checked for a platform meeting, so none is served: {!r}", e)
                    for card in cards:
                        card.jurisdiction_id = None
                        card.jurisdiction_place_name = None
        except asyncpg.exceptions.UndefinedTableError:
            cards = []  # not published yet: we hold none
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Platform meeting query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load the meeting") from e
    if not cards:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return await redact_response(cards[0], TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)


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
    topic: Optional[str] = Query(
        None, description="A topic of the short list (GET /api/meetings/topics), e.g. housing-and-zoning — keep only "
                          "meetings with a decision on it; each card leads with that decision.",
    ),
    decided: bool = Query(
        False, description="Keep only meetings with a decision a card can lead with (not a vote on the agenda or minutes).",
    ),
    split: bool = Query(
        False, description="Keep only meetings where a No vote is on record for a decision; each card leads with it.",
    ),
    has_decisions: bool = Query(
        False, description="Keep only read meetings with at least one decision, each with one its card can lead with. With "
                           "theme, that decision is on the theme.",
    ),
    split_vote: bool = Query(
        False, description="Keep only meetings with a decision that has at least one No vote; each card leads with it (as split).",
    ),
    since: Optional[date] = Query(
        None, description="ISO date — keep only meetings held on that day or later.",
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
        description="recent | places | interesting | decisions (default recent). places: the newest meeting of every "
                    "place, newest first, then each one's second newest.",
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
    asked = topic_by_slug(topic) if topic and topic.strip() else None
    if topic and topic.strip() and asked is None:
        raise HTTPException(status_code=422, detail=f"topic must be one of {[t.slug for t in DECISION_TOPICS]}")
    # One rule each (#5596): what /meetings asks for is what Home's `decided` and `split` ask for.
    decided, split = decided or has_decisions, split or split_vote
    # Under a theme, a meeting with decisions is one with a decision on that theme.
    led_by_theme = (theme or "").strip() if has_decisions or split_vote else ""

    with tracer.start_as_current_span("meetings-list") as span:
        span.set_attribute("meetings.jurisdiction_id", place_id or "")
        span.set_attribute("meetings.sort", sort_key)
        span.set_attribute("meetings.state_code", state_code or "")
        span.set_attribute("meetings.city", city or "")
        span.set_attribute("meetings.q", q or "")
        span.set_attribute("meetings.topic_id", topic_id or 0)
        span.set_attribute("meetings.theme", theme or "")
        span.set_attribute("meetings.question_id", question_id or "")
        span.set_attribute("meetings.topic", asked.slug if asked else "")
        span.set_attribute("meetings.decided", decided)
        span.set_attribute("meetings.split", split)
        span.set_attribute("meetings.has_decisions", has_decisions)
        span.set_attribute("meetings.since", since.isoformat() if since else "")
        span.set_attribute("meetings.body_type", body_type or "")
        span.set_attribute("meetings.limit", limit)
        span.set_attribute("meetings.offset", offset)

        themes: list[str] | None = None
        # Recent, unfiltered-by-content pages also carry not-yet-analyzed meetings.
        include_unanalyzed = (
            sort_key == "recent"
            and topic_id is None
            and not (theme and theme.strip())
            and not (question_id and question_id.strip())
            and asked is None
            and not decided
            and not split
        )
        span.set_attribute("meetings.include_unanalyzed", include_unanalyzed)

        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("meetings-list.query") as qspan:
                    if asked or led_by_theme:
                        themes = [r["primary_theme"] for r in await conn.fetch(_THEMES_SQL)]
                        if asked:
                            themes = themes_for(asked.slug, themes)
                        if led_by_theme:
                            themes = wordings_for(led_by_theme, themes)
                    where_sql, params = _build_filters(
                        # The decision itself says its theme. meeting_topic_link is built later than the decisions are
                        # read, so the newest meetings aren't in it yet, and they are the first the reader looks for.
                        topic_id, None if led_by_theme else theme, question_id,
                        state_code, city, q, body_type, place_id, themes, decided, split, since,
                    )
                    rows = None
                    # A place's own list first tries its two extra legs (#4605); a
                    # missing table serves it without them, then analyzed only.
                    attempts = [True, False] if (include_unanalyzed and place_id) else [False]
                    for place_legs in attempts if include_unanalyzed else []:
                        u_count, u_list, u_params = _recent_union_sql(
                            state_code, city, q, include_openpublica, body_type, place_id,
                            include_place_legs=place_legs, since=since,
                        )
                        try:
                            total = int(await conn.fetchval(u_count, *u_params) or 0)
                            rows = await conn.fetch(u_list, *u_params, limit, offset)
                            break
                        except asyncpg.exceptions.UndefinedTableError as e:
                            # A serving table not deployed here yet: drop the place
                            # legs, then serve the analyzed meetings alone, as before.
                            logger.warning(
                                "meeting list table unavailable ({}); serving {}", e,
                                "without the place legs" if place_legs else "analyzed meetings only",
                            )
                            rows = None
                    if rows is None:
                        if sort_key in ("recent", "places"):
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
                            SELECT {_CARD_COLS}, bt.body_type, bt.body_type_label, bt.jurisdiction_id,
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
        # An extra on each card: the list is still served when it can't be read.
        try:
            async with pool.acquire() as conn:
                await _add_lead_decisions(conn, items, themes)
        except Exception as e:  # noqa: BLE001 — an extra must never fail the list
            span.record_exception(e)
            logger.warning("Lead decisions not added to the meetings list: {!r}", e)
        if has_decisions:
            try:
                async with pool.acquire() as conn:
                    await _add_held_counts(conn, items)
            except Exception as e:  # noqa: BLE001 — an extra must never fail the list
                span.record_exception(e)
                logger.warning("Decision counts not checked on the meetings list: {!r}", e)
        try:
            async with pool.acquire() as conn:
                await _add_moments(conn, items)
        except Exception as e:  # noqa: BLE001 — an extra must never fail the list
            span.record_exception(e)
            logger.warning("Decision moments not added to the meetings list: {!r}", e)
        try:
            async with pool.acquire() as conn:
                await _add_linked_places(conn, items)
        except Exception as e:  # noqa: BLE001 — an extra must never fail the list
            span.record_exception(e)
            logger.warning("Linked places not added to the meetings list: {!r}", e)
        # A place id is served only once checked. If the check can't run, no card has one.
        try:
            async with pool.acquire() as conn:
                await _vouch_places(conn, items)
        except Exception as e:  # noqa: BLE001 — an extra must never fail the list
            span.record_exception(e)
            logger.warning("Place ids not checked on the meetings list, so none is served: {!r}", e)
            for card in items:
                card.jurisdiction_id = None
                card.jurisdiction_place_name = None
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
