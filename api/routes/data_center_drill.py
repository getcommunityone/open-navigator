"""The records behind each "Who spoke up" number on the data center story (#1288).

Each list endpoint here returns the rows one story KPI counts, with the same filter the KPI's own
endpoint uses, so the list's total equals the number on the tile:

* ``GET /api/data-centers/speakers?side=for|against|question`` — the counted public speakers behind
  "spoke for / against / asked a question" (``/positions`` sums ``data_center_meeting_position``,
  whose per-meeting counts are these ``data_center_public_comment`` rows).
* ``GET /api/data-centers/vote-decisions?side=for|against`` — the decisions with a recorded tally behind
  "votes for / against"; ``total_votes`` is the tile (a sum of votes), ``total_decisions`` the rows.
* ``GET /api/data-centers/comments`` — the caption-segmented public comments behind the
  ``/comment-metrics`` counts (all, ``ai=true``, or ``company=<key>``). The mart carries no comment text
  (privacy by construction, #1233), so these rows link to the moment in the recording instead of quoting.
* ``GET /api/data-centers/comment-meetings?concern=<key>`` (or ``company=<key>``) — the meetings behind one bar of
  ``/comment-metrics``' concerns or companies (#5567): ``total_speakers`` is the bar, and each meeting gives the
  second one of its speakers raised it at.

Every row is a real row of a ``public`` mart; nothing is invented or defaulted (CLAUDE.md, No Fabricated
Data). Residents appear only as the mart's "First L." (``speaker_display_name``); a comment flagged as a
possible minor is listed (so the count still adds up) with its name, link and keywords withheld (AGENTS.md,
Privacy). Each response echoes the applied scope so the list's label matches the data.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.data_center_comments import CONCERN_LABELS, ENTITY_LABELS, scope_for
from api.routes.data_center_comments import _where as comment_where
from api.routes.data_centers import DATA_CENTER_TOPIC_ID, JobClaimScope, build_scope, jump_url, place_match
from api.routes.search_postgres import get_db_pool
from api.town_governments import TOWN_ID_HELP
from api.topic_readings import youtube_watch_url
from api.privacy_redaction import SNIPPET_FIELDS, TEXT_FIELDS, redact_response

router = APIRouter(prefix="/data-centers", tags=["data-centers"])
tracer = trace.get_tracer(__name__)

PAGE_DEFAULT = 25
PAGE_MAX = 100

# The dbt macro data_center_regex() in Python, to mark the data center words inside a verbatim quote.
DATA_CENTER_RE = re.compile(r"\b(data[ -]?cent(?:er|re)s?|datacent(?:er|re)s?|hyperscal(?:e|er|ers)?)\b", re.IGNORECASE)

WITHHELD_MINOR = "The speaker may be a minor, so the name, the link and the keywords are withheld."
NO_TEXT_NOTE = (
    "One row per speaker (#1383); their caption segments are stored without their words (privacy by construction, "
    "#1233), so each row links to its moment in the recording and quotes only the short phrase behind its stance shape."
)


def mark_terms(quote: str | None) -> str | None:
    """The quote with each data center word wrapped in <mark> (for highlightSnippet); any <mark> already in the
    text is removed first so only our marks remain. The words themselves are unchanged."""
    if quote is None:
        return None
    clean = re.sub(r"</?mark>", "", quote)
    return DATA_CENTER_RE.sub(lambda m: f"<mark>{m.group(0)}</mark>", clean)


def applied_scope(state: str | None, city: str | None) -> JobClaimScope:
    """The scope ``/positions`` and ``/decisions`` apply: state, then city matched by its whole jurisdiction name (#946)."""
    s = build_scope(state, city, None)
    return JobClaimScope(
        level="city" if s.city else ("state" if s.state_code else "national"),
        state_code=s.state_code,
        state=s.state,
        city=s.city,
    )


def position_where(scope: JobClaimScope, params: list[Any]) -> str:
    """The ``/positions`` totals filter, on the joined ``data_center_meeting_position p``."""
    where: list[str] = []
    if scope.state_code:
        params.append(scope.state_code)
        where.append(f"p.state_code = ${len(params)}")
    if scope.city:
        where.append(place_match("p.jurisdiction_name", scope.city, params))
    return " AND ".join(where) or "TRUE"


# --- speakers -----------------------------------------------------------------------------------------------------


class Speaker(BaseModel):
    public_comment_id: str
    quote: str | None = Field(None, description="The speaker's own words, verbatim from the transcript.")
    quote_highlighted: str | None = Field(None, description="The same words with data center terms in <mark>.")
    speaker_display_name: str | None = Field(None, description='"First L."; null when no name was heard.')
    speaker_role: str | None = None
    match_basis: str | None = Field(
        None, description="Why it counts: data_center_decision, data_center_item, own_words or same_item."
    )
    decision_headline: str | None = Field(None, description="The item the comment is on, when there is one.")
    event_decision_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    meeting_date: date | None = None
    video_url: str | None = None
    start_seconds: float | None = None
    jump_url: str | None = None


class SpeakersResponse(BaseModel):
    scope: JobClaimScope
    side: Literal["for", "against", "question"]
    available: bool = True
    total: int | None = Field(None, description="Every counted speaker on this side in scope (the tile's number).")
    limit: int
    offset: int
    items: list[Speaker] = Field(default_factory=list)


def build_speaker_queries(
    scope: JobClaimScope, side: str, limit: int, offset: int
) -> tuple[str, list[Any], str, list[Any]]:
    """(count SQL, params, page SQL, params). The rows the ``data_center_meeting_position`` speaker counts are made
    of: counted comments on the side, scoped on their meeting's position row exactly as ``/positions`` scopes."""
    params: list[Any] = [side]
    where = position_where(scope, params)
    base = (
        "FROM data_center_public_comment c "
        "JOIN data_center_meeting_position p ON p.data_center_meeting_position_id = c.data_center_meeting_position_id "
        f"WHERE c.is_counted AND c.stance_bucket = $1 AND {where}"
    )
    count_sql = f"SELECT count(*)::int AS n {base}"
    page_params = [*params, limit, offset]
    page_sql = (
        "SELECT c.public_comment_id, c.quote, c.speaker_display_name, c.speaker_role, c.match_basis, "
        "c.decision_headline, c.event_decision_id, p.jurisdiction_name, p.state_code, "
        "coalesce(c.meeting_date, p.meeting_date) AS meeting_date, c.video_url, c.start_seconds::float8 AS start_seconds "
        f"{base} "
        "ORDER BY coalesce(c.meeting_date, p.meeting_date) DESC NULLS LAST, c.event_meeting_id, "
        "c.start_seconds NULLS LAST, c.public_comment_id "
        f"LIMIT ${len(page_params) - 1} OFFSET ${len(page_params)}"
    )
    return count_sql, params, page_sql, page_params


@router.get("/speakers", response_model=SpeakersResponse)
async def data_center_speakers(
    side: Literal["for", "against", "question"] = Query(..., description="The tile: for, against or question."),
    state: str | None = Query(None, description="2-letter state code (a full name is normalized)."),
    city: str | None = Query(None, description="City; the place by its whole name, not a longer name containing it (Jefferson is not Jefferson County)."),
    limit: int = Query(PAGE_DEFAULT, ge=1, le=PAGE_MAX),
    offset: int = Query(0, ge=0),
) -> SpeakersResponse:
    """
    The public speakers behind "spoke for", "spoke against" or "asked a question" on the story's "Who spoke up"
    screen, each with their own words and the moment in the recording. ``total`` equals the tile.

    Example:
        GET /api/data-centers/speakers?side=against&state=AZ
    """
    scope = applied_scope(state, city)
    count_sql, params, page_sql, page_params = build_speaker_queries(scope, side, limit, offset)
    with tracer.start_as_current_span("data-centers.speakers") as span:
        span.set_attribute("drill.side", side)
        span.set_attribute("drill.scope_level", scope.level)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                count_rows = await conn.fetch(count_sql, *params)
                rows = await conn.fetch(page_sql, *page_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("data-centers speakers: mart not loaded ({})", e)
            return await redact_response(SpeakersResponse(scope=scope, side=side, available=False, limit=limit, offset=offset), TEXT_FIELDS)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("data-centers speakers error (scope={}): {}", scope.model_dump(), e)
            raise HTTPException(status_code=500, detail="Failed to load the speakers")
        items: list[Speaker] = []
        for r in rows:
            row = dict(r)
            row["quote_highlighted"] = mark_terms(row.get("quote"))
            row["jump_url"] = jump_url(row["video_url"], row.get("start_seconds")) if row.get("video_url") else None
            items.append(Speaker(**row))
        total = int(count_rows[0]["n"]) if count_rows else 0
        span.set_attribute("drill.total", total)
        return await redact_response(SpeakersResponse(scope=scope, side=side, total=total, limit=limit, offset=offset, items=items), TEXT_FIELDS)


# --- votes --------------------------------------------------------------------------------------------------------


class VoteDecision(BaseModel):
    data_center_decision_id: str
    headline: str | None = None
    outcome: str | None = None
    votes_for: int
    votes_against: int
    meeting_date: date | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    video_url: str | None = None
    decision_url: str | None = Field(None, description="Site path of the decision's page (/decisions/:id).")


class VoteDecisionsResponse(BaseModel):
    scope: JobClaimScope
    side: Literal["for", "against"]
    available: bool = True
    total_decisions: int | None = Field(None, description="Decisions with a recorded tally and a vote on this side.")
    total_votes: int | None = Field(None, description="Their votes on this side summed: the tile's number.")
    limit: int
    offset: int
    items: list[VoteDecision] = Field(default_factory=list)


def build_vote_queries(
    scope: JobClaimScope, side: str, limit: int, offset: int
) -> tuple[str, list[Any], str, list[Any]]:
    """(totals SQL, params, page SQL, params). ``data_center_meeting_position`` sums the tallies of the meeting's data
    center decisions where both sides parse; ``topic_decision`` (the data center rows, #6119) carries votes_for / votes_against only for
    those. Decisions with 0 votes on the side add nothing to the tile and are left out of its list."""
    col = "votes_for" if side == "for" else "votes_against"
    params: list[Any] = []
    where = position_where(scope, params)
    base = (
        "FROM topic_decision d "
        # #2904: Open Publica rows have no event_meeting_id (null on both sides), so the video_id meeting key joins them.
        "JOIN data_center_meeting_position p ON p.event_meeting_id IS NOT DISTINCT FROM d.event_meeting_id "
        "AND p.video_id IS NOT DISTINCT FROM d.video_id "
        f"WHERE d.topic_id = {DATA_CENTER_TOPIC_ID} AND d.votes_for IS NOT NULL AND d.votes_against IS NOT NULL AND d.{col} > 0 AND {where}"
    )
    totals_sql = f"SELECT count(*)::int AS decisions, coalesce(sum(d.{col}), 0)::int AS votes {base}"
    page_params = [*params, limit, offset]
    page_sql = (
        "SELECT d.decision_id AS data_center_decision_id, d.headline, d.outcome, d.votes_for, d.votes_against, d.meeting_date, "
        "p.jurisdiction_name, p.state_code, d.video_url, d.decision_url "
        f"{base} ORDER BY d.meeting_date DESC NULLS LAST, d.decision_id "
        f"LIMIT ${len(page_params) - 1} OFFSET ${len(page_params)}"
    )
    return totals_sql, params, page_sql, page_params


@router.get("/vote-decisions", response_model=VoteDecisionsResponse)
async def data_center_vote_decisions(
    side: Literal["for", "against"] = Query(..., description="The tile: for or against."),
    state: str | None = Query(None, description="2-letter state code (a full name is normalized)."),
    city: str | None = Query(None, description="City; the place by its whole name, not a longer name containing it (Jefferson is not Jefferson County)."),
    limit: int = Query(PAGE_DEFAULT, ge=1, le=PAGE_MAX),
    offset: int = Query(0, ge=0),
) -> VoteDecisionsResponse:
    """
    The decisions behind "votes for" or "votes against": each data center decision with a recorded tally and at
    least one vote on that side, newest first. ``total_votes`` equals the tile.

    Example:
        GET /api/data-centers/vote-decisions?side=for&state=AL
    """
    scope = applied_scope(state, city)
    totals_sql, params, page_sql, page_params = build_vote_queries(scope, side, limit, offset)
    with tracer.start_as_current_span("data-centers.vote-decisions") as span:
        span.set_attribute("drill.side", side)
        span.set_attribute("drill.scope_level", scope.level)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                totals = await conn.fetch(totals_sql, *params)
                rows = await conn.fetch(page_sql, *page_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("data-centers vote-decisions: mart not loaded ({})", e)
            return await redact_response(VoteDecisionsResponse(scope=scope, side=side, available=False, limit=limit, offset=offset), SNIPPET_FIELDS)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("data-centers vote-decisions error (scope={}): {}", scope.model_dump(), e)
            raise HTTPException(status_code=500, detail="Failed to load the decisions")
        t = dict(totals[0]) if totals else {"decisions": 0, "votes": 0}
        return await redact_response(VoteDecisionsResponse(
            scope=scope,
            side=side,
            total_decisions=int(t["decisions"]),
            total_votes=int(t["votes"]),
            limit=limit,
            offset=offset,
            items=[VoteDecision(**dict(r)) for r in rows],
        ), SNIPPET_FIELDS)


# --- caption comments ---------------------------------------------------------------------------------------------


class CaptionComment(BaseModel):
    data_center_comment_id: str
    speaker_display_name: str | None = Field(None, description='"First L."; null when unknown or withheld.')
    possible_minor: bool = False
    withheld_reason: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    meeting_date: date | None = None
    start_seconds: float | None = None
    jump_url: str | None = Field(None, description="The recording at the comment's start; null for a possible minor.")
    concern_keys: list[str] = Field(default_factory=list)
    company_keys: list[str] = Field(default_factory=list)
    mentions_ai: bool | None = None
    stance_shape: str | None = Field(None, description="How the speaker states a position (clear_for, conditional, ...).")
    shape_cue_text: str | None = Field(None, description="The verbatim phrase behind the shape, to highlight.")
    segment_count: int | None = Field(None, description="Caption segments merged into this speaker's row.")
    attribution_method: str | None = Field(None, description="self_intro | chair_call | caption_marker_turn | official_roster_match | ai_extraction_held_by | voice_diarization.")
    attribution_confidence: float | None = Field(None, description="0-1, deterministic (seed speaker_attribution_rules).")
    attribution_tier: str | None = Field(None, description="high | medium | low. Low: the name is not served.")
    attribution_evidence: str | None = Field(None, description="The cue behind the attribution, never the name.")
    heat: int | None = Field(None, description="Comment heat 1-5; null when none (never guessed).")
    heat_method: str | None = Field(None, description="ai_meeting_analysis | rules | classifier.")
    heat_confidence: float | None = None
    possible_name: str | None = Field(None, description='"First L." candidate for a low-tier speaker; shown only on request.')


class CaptionCommentsResponse(BaseModel):
    scope: JobClaimScope
    year: str | None = Field(None, description="Calendar year filter as a string; null for all years.")
    filter: Literal["all", "ai", "company"] = "all"
    company: str | None = None
    available: bool = True
    total: int | None = Field(None, description="Every comment matching the filter in scope (the tile's number).")
    limit: int
    offset: int
    note: str = NO_TEXT_NOTE
    items: list[CaptionComment] = Field(default_factory=list)


def build_comment_queries(
    scope: JobClaimScope, year: int | None, ai: bool, company: str | None, limit: int, offset: int
) -> tuple[str, list[Any], str, list[Any]]:
    """(count SQL, params, page SQL, params) over ``data_center_comment`` with ``/comment-metrics``' own filter (its
    ``_where``), plus ``mentions_ai`` or the company key when the tile is one of those."""
    where, params = comment_where(scope, year)
    extra: list[str] = []
    if ai:
        extra.append("mentions_ai")
    if company:
        params = [*params, company]
        extra.append(f"${len(params)} = ANY(company_keys)")
    if extra:
        where = f"{where} AND {' AND '.join(extra)}" if where else f" WHERE {' AND '.join(extra)}"
    # One row per SPEAKER (#1383): the first matching segment carries the jump link; the position is merged.
    count_sql = f"SELECT count(DISTINCT meeting_speaker_id)::int AS n FROM data_center_comment{where}"
    page_params = [*params, limit, offset]
    page_sql = (
        # A low-tier name is not served as the speaker; it comes back as possible_name for an opt-in reveal (#1386).
        "SELECT d.data_center_comment_id, "
        "CASE WHEN p.attribution_tier = 'low' THEN 'Speaker ' || p.speaker_number::text ELSE p.speaker_label END "
        "AS speaker_display_name, "
        "coalesce(p.possible_minor, false) AS possible_minor, "
        "d.jurisdiction_name, d.state_code, d.meeting_date, d.start_seconds::float8 AS start_seconds, d.video_id, "
        "coalesce(d.concern_keys, '{}') AS concern_keys, coalesce(d.company_keys, '{}') AS company_keys, "
        "d.mentions_ai, p.stance_shape, p.shape_cue_text, p.segment_count, "
        "p.attribution_method, p.attribution_confidence::float8 AS attribution_confidence, p.attribution_tier, "
        "p.attribution_evidence, p.possible_name, p.heat, p.heat_method, p.heat_confidence::float8 AS heat_confidence "
        "FROM (SELECT DISTINCT ON (meeting_speaker_id) * FROM data_center_comment"
        f"{where} ORDER BY meeting_speaker_id, start_seconds NULLS LAST) AS d "
        "JOIN meeting_speaker_position p ON p.meeting_speaker_id = d.meeting_speaker_id "
        "ORDER BY d.meeting_date DESC NULLS LAST, d.jurisdiction_name, d.video_id, d.start_seconds NULLS LAST, "
        "d.data_center_comment_id "
        f"LIMIT ${len(page_params) - 1} OFFSET ${len(page_params)}"
    )
    return count_sql, params, page_sql, page_params


def shape_comment(row: dict[str, Any]) -> CaptionComment:
    video_id = row.pop("video_id", None)
    if row.get("possible_minor"):
        return CaptionComment(
            data_center_comment_id=row["data_center_comment_id"],
            possible_minor=True,
            withheld_reason=WITHHELD_MINOR,
            jurisdiction_name=row.get("jurisdiction_name"),
            state_code=row.get("state_code"),
            meeting_date=row.get("meeting_date"),
        )
    # #2943: youtube_watch_url is None for an 'openpublica:<id>' meeting (no YouTube page), so no jump link is built.
    url = youtube_watch_url(video_id)
    row["jump_url"] = jump_url(url, row.get("start_seconds")) if url else None
    return CaptionComment(**row)


@router.get("/comments", response_model=CaptionCommentsResponse)
async def data_center_caption_comments(
    year: int = Query(2026, ge=0, le=2100, description="Meeting year (default 2026); 0 for all years."),
    state: str | None = Query(None, description="2-letter code or full state name."),
    city: str | None = Query(None, description="City or county, matched by its whole name (#946)."),
    ai: bool = Query(False, description="Only comments that mention AI (the 'Mention AI' tile)."),
    company: str | None = Query(None, max_length=64, description="Only comments naming this company key."),
    limit: int = Query(PAGE_DEFAULT, ge=1, le=PAGE_MAX),
    offset: int = Query(0, ge=0),
) -> CaptionCommentsResponse:
    """
    The public comments behind the caption counts under "Who spoke up" ("60 public comments", "Mention AI",
    "Name Google"): each comment's place, date, speaker ("First L." when known) and the link to its moment in
    the recording. ``total`` equals the tile. No comment text is served (see ``note``).

    Example:
        GET /api/data-centers/comments?year=2026&state=AL
    """
    scope = build_scope(state, city, None)
    year_filter = year or None
    company_key = company.strip() if company and company.strip() else None
    count_sql, params, page_sql, page_params = build_comment_queries(
        scope, year_filter, ai, company_key, limit, offset
    )
    flt: Literal["all", "ai", "company"] = "ai" if ai else ("company" if company_key else "all")
    with tracer.start_as_current_span("data-centers.comments") as span:
        span.set_attribute("drill.filter", flt)
        span.set_attribute("drill.scope_level", scope.level)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                count_rows = await conn.fetch(count_sql, *params)
                rows = await conn.fetch(page_sql, *page_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("data-centers comments: mart not loaded ({})", e)
            return await redact_response(CaptionCommentsResponse(
                scope=scope, year=str(year_filter) if year_filter else None, filter=flt, company=company_key,
                available=False, limit=limit, offset=offset,
            ), TEXT_FIELDS)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("data-centers comments error (scope={}): {}", scope.model_dump(), e)
            raise HTTPException(status_code=500, detail="Failed to load the comments")
        return await redact_response(CaptionCommentsResponse(
            scope=scope,
            year=str(year_filter) if year_filter else None,
            filter=flt,
            company=company_key,
            total=int(count_rows[0]["n"]) if count_rows else 0,
            limit=limit,
            offset=offset,
            items=[shape_comment(dict(r)) for r in rows],
        ), TEXT_FIELDS)


# --- the meetings behind one concern or company (#5567) ----------------------------------------------------------------


class CommentMeeting(BaseModel):
    video_id: str
    jurisdiction_name: str | None = None
    state_code: str | None = None
    meeting_date: date | None = None
    speakers: int = Field(..., description="Speakers at this meeting who raised it.")
    speakers_total: int = Field(..., description="Every counted public speaker on data centers at this meeting.")
    start_seconds: float | None = Field(
        None, description="Where the first of them raised it; null when every one may be a minor."
    )


class CommentMeetingsResponse(BaseModel):
    scope: JobClaimScope
    year: str | None = Field(None, description="Calendar year filter as a string; null for all years.")
    concern: str | None = None
    company: str | None = None
    label: str = Field(..., description="The concern's or company's name, as /comment-metrics gives it.")
    total_speakers: int = Field(0, description="The bar's own number: distinct speakers who raised it, in scope.")
    total_meetings: int = 0
    limit: int
    offset: int
    items: list[CommentMeeting] = Field(default_factory=list)


def build_comment_meeting_queries(
    scope: JobClaimScope, year: int | None, column: str, key: str, limit: int, offset: int
) -> tuple[str, list[Any], str, list[Any]]:
    """(totals SQL, params, page SQL, params) with ``/comment-metrics``' own filter. ``column`` is one of the two key
    columns, never a reader's text. A possible minor is counted, as the bar counts them, and never linked to."""
    if column not in ("concern_keys", "company_keys"):
        raise ValueError(column)
    where, params = comment_where(scope, year)
    params = [*params, key]
    raised = f"${len(params)} = ANY({column})"
    both = f"{where} AND {raised}" if where else f" WHERE {raised}"
    totals_sql = (
        "SELECT count(DISTINCT meeting_speaker_id)::int AS speakers, count(DISTINCT video_id)::int AS meetings "
        f"FROM data_center_comment{both}"
    )
    page_params = [*params, limit, offset]
    page_sql = (
        "SELECT video_id, max(jurisdiction_name) AS jurisdiction_name, max(state_code) AS state_code, "
        "max(meeting_date) AS meeting_date, "
        f"(count(DISTINCT meeting_speaker_id) FILTER (WHERE {raised}))::int AS speakers, "
        "count(DISTINCT meeting_speaker_id)::int AS speakers_total, "
        f"(min(start_seconds) FILTER (WHERE {raised} AND NOT coalesce(possible_minor, true)))::float8 AS start_seconds "
        f"FROM data_center_comment{where} GROUP BY video_id HAVING bool_or({raised}) "
        "ORDER BY speakers DESC, meeting_date DESC NULLS LAST, video_id "
        f"LIMIT ${len(page_params) - 1} OFFSET ${len(page_params)}"
    )
    return totals_sql, params, page_sql, page_params


@router.get("/comment-meetings", response_model=CommentMeetingsResponse)
async def data_center_comment_meetings(
    concern: str | None = Query(None, max_length=64, description="A concern key of /comment-metrics."),
    company: str | None = Query(None, max_length=64, description="A company key of /comment-metrics."),
    year: int = Query(2026, ge=0, le=2100, description="Meeting year (default 2026); 0 for all years."),
    state: str | None = Query(None, description="2-letter code or full state name."),
    city: str | None = Query(None, description="City or county, matched by its whole name (#946)."),
    town_id: str | None = Query(None, description=TOWN_ID_HELP),
    limit: int = Query(PAGE_DEFAULT, ge=1, le=PAGE_MAX),
    offset: int = Query(0, ge=0),
) -> CommentMeetingsResponse:
    """
    The meetings where speakers raised one concern, or named one company, most speakers first. Counts only: no comment
    text and no name. ``total_speakers`` equals the bar on /comment-metrics for the same scope.

    Example:
        GET /api/data-centers/comment-meetings?concern=water_use&year=2026&state=GA
    """
    concern_key = (concern or "").strip() or None
    company_key = (company or "").strip() or None
    if (concern_key is None) == (company_key is None):
        raise HTTPException(status_code=422, detail="Give a concern or a company, not both.")
    key = concern_key or company_key or ""
    label = (CONCERN_LABELS if concern_key else ENTITY_LABELS).get(key)
    if label is None:
        raise HTTPException(status_code=422, detail="Not one of the concerns or companies we count.")
    year_filter = year or None
    with tracer.start_as_current_span("data-centers.comment-meetings") as span:
        span.set_attribute("drill.key", key)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                scope = await scope_for(conn, state, city, town_id=town_id)
                span.set_attribute("drill.scope_level", scope.level)
                totals_sql, params, page_sql, page_params = build_comment_meeting_queries(
                    scope, year_filter, "concern_keys" if concern_key else "company_keys", key, limit, offset
                )
                totals = await conn.fetch(totals_sql, *params)
                rows = await conn.fetch(page_sql, *page_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("data-centers comment-meetings: mart not loaded ({})", e)
            raise HTTPException(status_code=503, detail="Comment-level data isn't built yet.") from e
        except HTTPException:
            raise
        except Exception as e:
            span.record_exception(e)
            logger.error("data-centers comment-meetings error (state={}, city={}, town={}): {}", state, city, town_id, e)
            raise HTTPException(status_code=500, detail="Failed to load the meetings") from e
        t = dict(totals[0]) if totals else {}
        return CommentMeetingsResponse(
            scope=scope,
            year=str(year_filter) if year_filter else None,
            concern=concern_key,
            company=company_key,
            label=label,
            total_speakers=int(t.get("speakers") or 0),
            total_meetings=int(t.get("meetings") or 0),
            limit=limit,
            offset=offset,
            items=[CommentMeeting(**dict(r)) for r in rows],
        )


# --- officials sided against the public (#1330) -----------------------------------------------------------------------


class DisagreementMeeting(BaseModel):
    """One meeting where the transcript reading found officials on the other side from the public (#1330)."""

    video_id: str
    jurisdiction_name: str | None = None
    state_code: str | None = None
    meeting_date: date | None = None
    public_lean: str | None = Field(None, description="The reading of the public's position (e.g. mostly_opposed).")
    official_lean: str | None = Field(None, description="The reading of officials' position (e.g. mostly_supportive).")
    outcome: str | None = Field(None, description="The reading of what the meeting did on the item, when one was read.")
    video_url: str | None = Field(None, description="The meeting's recording; null when it has none.")


class DisagreementMeetingsResponse(BaseModel):
    scope: JobClaimScope
    available: bool = Field(True, description="False when data_center_meeting_lean isn't loaded: total is null, not 0.")
    total: int | None = Field(None, description="Meetings in scope where officials sided against the public.")
    limit: int = PAGE_DEFAULT
    offset: int = 0
    items: list[DisagreementMeeting] = Field(default_factory=list)


def build_disagreement_queries(scope: JobClaimScope, limit: int, offset: int) -> tuple[str, list[Any], str, list[Any]]:
    """(total SQL, params, page SQL, params): the ``officials_sided_against_public`` meetings of the reading, the same flag
    caption-facts counts as ``disagreement_meetings``, so the list's total equals the number tapped."""
    params: list[Any] = []
    where = ["l.officials_sided_against_public"]
    if scope.state_code:
        params.append(scope.state_code)
        where.append(f"l.state_code = ${len(params)}")
    if scope.city:
        where.append(place_match("l.jurisdiction_name", scope.city, params))
    where_sql = " AND ".join(where)
    total_sql = f"SELECT count(*)::int AS n FROM data_center_meeting_lean l WHERE {where_sql}"
    page_params = [*params, limit, offset]
    page_sql = (
        "SELECT l.video_id, l.jurisdiction_name, l.state_code, l.meeting_date, l.public_lean, l.official_lean, "
        "l.dc_outcome AS outcome, "
        # #2904: an Open Publica meeting (video_id 'openpublica:<id>') links to the recording its mention rows carry.
        "CASE WHEN l.video_id LIKE 'openpublica:%' THEN (SELECT m.video_url FROM data_center_meeting_mention m "
        "WHERE m.video_id = l.video_id AND m.video_url IS NOT NULL LIMIT 1) "
        # #2943: the YouTube branch below only sees ids that are not 'openpublica:...' (guarded by the first WHEN).
        "WHEN l.video_id IS NOT NULL THEN 'https://www.youtube.com/watch?v=' || l.video_id END AS video_url "
        f"FROM data_center_meeting_lean l WHERE {where_sql} "
        "ORDER BY l.meeting_date DESC NULLS LAST, l.video_id "
        f"LIMIT ${len(page_params) - 1} OFFSET ${len(page_params)}"
    )
    return total_sql, params, page_sql, page_params


@router.get("/disagreement-meetings", response_model=DisagreementMeetingsResponse)
async def data_center_disagreement_meetings(
    state: str | None = Query(None, description="2-letter state code (a full name is normalized)."),
    city: str | None = Query(None, description="City; the place by its whole name, not a longer name containing it (Jefferson is not Jefferson County)."),
    limit: int = Query(PAGE_DEFAULT, ge=1, le=PAGE_MAX),
    offset: int = Query(0, ge=0),
) -> DisagreementMeetingsResponse:
    """
    The meetings behind "officials sided against the public in N meetings" (#1330), newest first. ``total`` equals the
    caption facts' ``disagreement_meetings`` for the same scope.

    Example:
        GET /api/data-centers/disagreement-meetings?state=GA
    """
    scope = applied_scope(state, city)
    total_sql, params, page_sql, page_params = build_disagreement_queries(scope, limit, offset)
    with tracer.start_as_current_span("data-centers.disagreement-meetings") as span:
        span.set_attribute("drill.scope_level", scope.level)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                totals = await conn.fetch(total_sql, *params)
                rows = await conn.fetch(page_sql, *page_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("data-centers disagreement-meetings: mart not loaded ({})", e)
            return DisagreementMeetingsResponse(scope=scope, available=False, limit=limit, offset=offset)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("data-centers disagreement-meetings error (scope={}): {}", scope.model_dump(), e)
            raise HTTPException(status_code=500, detail="Failed to load the meetings")
        n = int(dict(totals[0])["n"]) if totals else 0
        return DisagreementMeetingsResponse(
            scope=scope,
            total=n,
            limit=limit,
            offset=offset,
            items=[DisagreementMeeting(**dict(r)) for r in rows],
        )
