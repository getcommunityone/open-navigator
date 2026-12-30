"""
Flat, paginated decision-browse endpoint: GET /api/decisions.

Returns a single flat list of decision cards in the EXACT same shape the
homepage "Contested" lens uses (api/routes/lenses.py `LensCard`), so the
frontend reuses one card component for both the lenses feed and this browse /
filter view. NO transformation logic lives here — the scoring (conflict / money
/ interestingness_score) and the per-decision facts (votes, competing views,
dollar impact) are produced upstream in dbt and read straight off the already-
modeled public.item_interestingness serving table. This endpoint only filters,
orders, paginates, and shapes rows.

Card primitives are imported from lenses.py (`stats_contested`, `build_card`),
which are intentionally public so this list view stays byte-for-byte consistent
with the Contested lens card (same stats, same headline/jurisdiction logic, same
`url` = /decisions/{event_decision_id}).

Filters are all query-time (no new dbt models):
- topic_id    -> resolve_topic_tsquery() + JOIN event_decision.search_tsv
- question_id -> EXISTS against public.question_instance (local_decision)
- state       -> normalize_state_input() -> ii.state_code
- jurisdiction_id -> ii.jurisdiction_id, one government by its exact id (#5595)
- topic       -> the wordings of one topic of api/decision_topics.py -> ii.primary_theme (#5595)
- city / q    -> ILIKE over the display columns

Patterns mirror lenses.py / decisions.py: asyncpg pool via get_db_pool(), an
OpenTelemetry span around the query work, and the wire-format rule (each stat
`value` is a string, `date` is an ISO date string) handled by the shared
LensCard helpers.
"""
from __future__ import annotations

from typing import Any, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.decision_topics import DECISION_TOPICS, themes_for, topic_by_slug
from api.meeting_type import meeting_type_available, meeting_type_subquery
from api.place_scope import clean_place_id
from api.routes.lenses import (
    LensCard,
    body_name_subquery,
    build_card,
    contested_where,
    speaker_ids_subquery,
    stats_contested,
    video_id_subquery,
)
from api.routes.search import resolve_topic_tsquery, require_cause_tsquery
from api.routes.search_postgres import get_db_pool, normalize_state_input
from api.privacy_redaction import SNIPPET_FIELDS, redact_response

router = APIRouter(prefix="/decisions", tags=["decisions"])

tracer = trace.get_tracer(__name__)


class DecisionListPagination(BaseModel):
    """Pagination envelope for the flat decision list."""
    total: int
    limit: int
    offset: int


class DecisionListResponse(BaseModel):
    """A flat, paginated page of Contested-shaped decision cards."""
    items: List[LensCard]
    pagination: DecisionListPagination


# Columns the shared card helpers read off each row. stats_contested() touches
# total_votes / votes_yes / votes_no / competing_views_count / net_dollar_impact;
# build_card() (via headline / jurisdiction_label / iso_date) touches title /
# summary / jurisdiction_name / city / state_code / state / occurred_at /
# event_decision_id. interestingness_score is selected for the `interesting` sort.
_CARD_COLS = """
    ii.event_decision_id,
    ii.title,
    ii.summary,
    ii.jurisdiction_name,
    ii.state_code,
    ii.state,
    ii.city,
    ii.occurred_at,
    ii.votes_yes,
    ii.votes_no,
    ii.total_votes,
    ii.competing_views_count,
    ii.net_dollar_impact,
    ii.interestingness_score,
    ii.outcome
"""

# Sort modes. `contested` leads with the most opposing views, then the closest
# vote among rows that actually have a tally (a 5-4 reads as more contested than
# a 9-0), then most recent. `recent` and `interesting` are straight orderings.
# Match-evidence snippet (CLAUDE.md "Show the Match Evidence on Filtered Tiles").
# When a topic/cause filter is active we surface the passage of the decision text
# (headline + statement — the same text its search_tsv is built from, i.e. what
# the filter actually matched) with the matched terms wrapped in <mark>…</mark>,
# so each tile shows WHY it matched the pill, not just a title. ts_headline only
# detoasts the result window. Mirrors the decision leg of search_postgres.py.
_DECISION_TEXT_EXPR = (
    "concat_ws('. ', NULLIF(ed.headline, ''), NULLIF(ed.decision_statement, ''))"
)
_HL_OPTS = "'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>'"


# "Disputed" is a rule, not only an order (#4567, #4618): shared with the Disputed decisions lens and
# contested_count in lenses.py so the total, the lens count and the cards agree.
_CONTESTED_WHERE = contested_where("ii")

_ORDER_BY = {
    # Closest split vote first, then the most views raised, then the newest.
    "contested": (
        "CASE WHEN COALESCE(ii.total_votes, 0) > 0 "
        "THEN abs(COALESCE(ii.votes_yes, 0) - COALESCE(ii.votes_no, 0)) END ASC NULLS LAST, "
        "ii.competing_views_count DESC NULLS LAST, "
        "ii.occurred_at DESC NULLS LAST"
    ),
    "recent": "ii.occurred_at DESC NULLS LAST",
    "interesting": "ii.interestingness_score DESC NULLS LAST",
}


def _build_filters(
    topic_tsquery: Optional[str],
    question_id: Optional[str],
    state_code: Optional[str],
    city: Optional[str],
    q: Optional[str],
    meeting_id: Optional[int] = None,
    outcome: Optional[str] = None,
    place_id: Optional[str] = None,
    themes: Optional[List[str]] = None,
) -> tuple[str, str, List[Any], str]:
    """
    Build the shared FROM/JOIN clause + WHERE predicate + ordered params + the
    match-evidence snippet expression.

    Returns (from_sql, where_sql, params, snippet_sql). `from_sql` always starts
    with ``item_interestingness ii`` and only adds the event_decision JOIN when a
    topic filter is active (so the common path stays a single-table scan).
    `where_sql` is a complete predicate ('TRUE' when unfiltered) and `params` are
    positional ($1, $2, ...) in the order the clauses reference them — the caller
    appends LIMIT / OFFSET (list endpoint) or nothing (count). `snippet_sql` is a
    SELECT-list expression: a ts_headline over the matched decision text when a
    topic/cause filter is active (so each tile shows why it matched), else 'NULL'.
    """
    from_sql = "item_interestingness ii"
    clauses: List[str] = []
    params: List[Any] = []
    snippet_sql = "NULL"
    idx = 1

    if topic_tsquery is not None:
        # Narrow to decisions whose searchable text matches the topic's keyword
        # set. search_tsv is the GIN-indexed vector on event_decision; the topic
        # OR-tsquery is built injection-safe by resolve_topic_tsquery().
        from_sql += (
            " JOIN event_decision ed "
            "ON ed.event_decision_id = ii.event_decision_id"
        )
        clauses.append(f"ed.search_tsv @@ to_tsquery('english', ${idx})")
        params.append(topic_tsquery)
        # Same param reused in the SELECT-list snippet: highlight the matched
        # passage of the decision text against the very tsquery that matched it.
        snippet_sql = (
            f"ts_headline('english', {_DECISION_TEXT_EXPR}, "
            f"to_tsquery('english', ${idx}), {_HL_OPTS})"
        )
        idx += 1

    if question_id:
        # outcome (#499): the question's outcome family (question_instance.
        # outcome_family, the rollup's rule) — only meaningful with a question.
        outcome_sql = ""
        if outcome:
            outcome_sql = f" AND qi.outcome_family = ${idx + 1}"
        clauses.append(
            f"EXISTS (SELECT 1 FROM question_instance qi "
            f"WHERE qi.source_id = ii.event_decision_id "
            f"AND qi.source_type = 'local_decision' "
            f"AND qi.question_id = ${idx}{outcome_sql})"
        )
        params.append(question_id)
        idx += 1
        if outcome:
            params.append(outcome)
            idx += 1

    if meeting_id is not None:
        # Drill into a single meeting's decisions (meeting card -> decisions).
        # item_interestingness.meeting_id == event_meeting.event_meeting_id.
        clauses.append(f"ii.meeting_id = ${idx}")
        params.append(meeting_id)
        idx += 1

    if place_id:
        # One government, by id (#5595). Its state and city are decided by it, and a city and its county can share a name.
        clauses.append(f"ii.jurisdiction_id = ${idx}")
        params.append(place_id)
        idx += 1
        state_code = city = None

    if themes is not None:
        clauses.append(f"ii.primary_theme = ANY(${idx}::text[])")
        params.append(themes)
        idx += 1

    if state_code:
        clauses.append(f"ii.state_code = ${idx}")
        params.append(state_code)
        idx += 1

    if city and city.strip():
        clauses.append(
            f"(ii.city ILIKE ${idx} OR ii.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{city.strip()}%")
        idx += 1

    if q and q.strip():
        clauses.append(
            f"(ii.title ILIKE ${idx} OR ii.summary ILIKE ${idx} "
            f"OR ii.primary_theme ILIKE ${idx} OR ii.jurisdiction_name ILIKE ${idx})"
        )
        params.append(f"%{q.strip()}%")
        idx += 1

    where_sql = " AND ".join(clauses) if clauses else "TRUE"
    return from_sql, where_sql, params, snippet_sql


# The result is the record's own sentence at times, so it is cleaned of names and addresses like the headline (#5595).
_CARD_TEXT_FIELDS = SNIPPET_FIELDS | {"outcome"}
_THEMES_SQL = "SELECT DISTINCT primary_theme FROM item_interestingness WHERE primary_theme IS NOT NULL"


@router.get("", response_model=DecisionListResponse)
async def list_decisions(
    topic_id: Optional[List[int]] = Query(
        None, description="Named civic topic(s) (public.civicsearch_topic) — "
                          "repeatable. Keeps decisions matching ANY selected "
                          "topic's keyword set against the decision text.",
    ),
    cause_id: Optional[str] = Query(
        None, description="EveryOrg cause slug (e.g. 'education','health') — keep "
                          "only decisions whose text matches that cause's keyword "
                          "set. ANDs with topic_id when both are given.",
    ),
    question_id: Optional[str] = Query(
        None, description="Policy-question id — keep only decisions that "
                          "instantiate it (public.question_instance).",
    ),
    outcome: Optional[Literal["approved", "denied", "moratorium", "deferred", "other"]] = Query(
        None, description="With question_id: keep only decisions in this outcome family "
                          "(question_instance.outcome_family). Ignored without question_id.",
    ),
    meeting_id: Optional[int] = Query(
        None, description="Meeting id — keep only decisions from this meeting "
                          "(item_interestingness.meeting_id = event_meeting_id).",
    ),
    jurisdiction_id: Optional[str] = Query(
        None, description="One government, by its exact id; state and city are then ignored (#5595).",
    ),
    topic: Optional[str] = Query(
        None, description="One topic of the short list (the values of GET /api/places/{id}/decision-topics and of the "
                          "topic filter of GET /api/meetings), e.g. housing-and-zoning (#5595).",
    ),
    state: Optional[str] = Query(
        None, description="2-letter code or full state name (normalized).",
    ),
    city: Optional[str] = Query(
        None, description="City name (ILIKE on city / jurisdiction_name).",
    ),
    q: Optional[str] = Query(
        None, description="Free-text filter (ILIKE) over title / summary / "
                          "theme / jurisdiction.",
    ),
    sort: str = Query(
        "contested",
        description="contested | recent | interesting (default contested). contested lists only disputed "
                    "decisions: past two years, a split vote, or with no vote at least two views raised.",
    ),
    limit: int = Query(24, ge=1, le=100, description="Page size (1..100)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> DecisionListResponse:
    """
    Flat, paginated list of decision cards (same shape as the Contested lens).

    Reads public.item_interestingness and renders each row with the shared
    Contested-lens card helpers, so the frontend can reuse one card component.
    All filters are optional and query-time; `total` is a COUNT over the same
    filtered set (ignoring limit/offset). A `topic_id` that resolves to no usable
    keywords returns an empty page with total 0 (an empty topic must not silently
    fall through to the unfiltered feed).

    Example::

        GET /api/decisions?state=MA&sort=contested&limit=24&offset=0
    """
    sort_key = (sort or "contested").lower()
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

    with tracer.start_as_current_span("decisions-list") as span:
        span.set_attribute("decisions.jurisdiction_id", place_id or "")
        span.set_attribute("decisions.topic", asked.slug if asked else "")
        span.set_attribute("decisions.sort", sort_key)
        span.set_attribute("decisions.state_code", state_code or "")
        span.set_attribute("decisions.city", city or "")
        span.set_attribute("decisions.q", q or "")
        span.set_attribute(
            "decisions.topic_id", ",".join(str(t) for t in topic_id) if topic_id else ""
        )
        span.set_attribute("decisions.question_id", question_id or "")
        span.set_attribute("decisions.outcome", outcome or "")
        span.set_attribute("decisions.meeting_id", meeting_id or 0)
        span.set_attribute("decisions.limit", limit)
        span.set_attribute("decisions.offset", offset)

        # Resolve each selected topic to an OR-tsquery, then OR them together so
        # the cards match ANY of the chosen topics. A supplied-but-empty set
        # (unknown ids / no usable keywords) means "no matches" — return an
        # honest empty page rather than the whole unfiltered feed.
        topic_tsquery: Optional[str] = None
        if topic_id:
            sub = [f"({tq})" for tid in topic_id
                   if (tq := await resolve_topic_tsquery(tid))]
            span.set_attribute("decisions.topic_resolved", bool(sub))
            if not sub:
                return await redact_response(DecisionListResponse(
                    items=[],
                    pagination=DecisionListPagination(
                        total=0, limit=limit, offset=offset
                    ),
                ), SNIPPET_FIELDS)
            topic_tsquery = " | ".join(sub)

        # Cause filter: resolve to an OR-tsquery and AND it onto the topic filter
        # (a cause is just another keyword cluster, matched against the same
        # decision search_tsv — cause -> decision). Unknown / NTEE cause_ids are
        # rejected with 400 so the scope label never claims a filter that was
        # dropped (#578).
        if cause_id:
            span.set_attribute("decisions.cause_id", cause_id)
            cause_tsquery = require_cause_tsquery(cause_id)
            span.set_attribute("decisions.cause_resolved", True)
            topic_tsquery = (
                f"({topic_tsquery}) & ({cause_tsquery})"
                if topic_tsquery else cause_tsquery
            )

        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("decisions-list.query") as qspan:
                    themes = themes_for(asked.slug, [r["primary_theme"] for r in await conn.fetch(_THEMES_SQL)]) if asked else None
                    from_sql, where_sql, params, snippet_sql = _build_filters(
                        topic_tsquery, question_id, state_code, city, q, meeting_id, outcome, place_id, themes
                    )
                    if themes is not None and snippet_sql == "NULL":
                        snippet_sql = "ii.summary"  # what was decided, in the record's words: why it is under this topic
                    if sort_key == "contested":
                        where_sql = f"({where_sql}) AND {_CONTESTED_WHERE}"
                    count_sql = f"SELECT COUNT(*) FROM {from_sql} WHERE {where_sql}"
                    total = int(await conn.fetchval(count_sql, *params) or 0)
                    qspan.set_attribute("decisions.total", total)

                    limit_idx = len(params) + 1
                    offset_idx = len(params) + 2
                    # NULL for every row when the type's relation is not published here (#840).
                    has_type = await meeting_type_available(conn)
                    qspan.set_attribute("decisions.meeting_type_available", has_type)
                    list_sql = f"""
                        SELECT {_CARD_COLS}, {video_id_subquery('ii')}, {meeting_type_subquery('ii', has_type)}, {speaker_ids_subquery('ii')}, {body_name_subquery('ii')}, {snippet_sql} AS snippet
                        FROM {from_sql}
                        WHERE {where_sql}
                        ORDER BY {_ORDER_BY[sort_key]}, ii.event_decision_id DESC
                        LIMIT ${limit_idx} OFFSET ${offset_idx}
                    """
                    rows = await conn.fetch(list_sql, *params, limit, offset)
                    qspan.set_attribute("decisions.row_count", len(rows))
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Decisions list query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load decisions")

        items = [build_card(r, "Disputed", stats_contested(r)) for r in rows]
        span.set_attribute("decisions.card_count", len(items))
        logger.info(
            "🗂️ Decisions list -> {}/{} cards (sort={}, state={}, city={})",
            len(items), total, sort_key, state_code, city,
        )

        return await redact_response(DecisionListResponse(
            items=items,
            pagination=DecisionListPagination(
                total=total, limit=limit, offset=offset
            ),
        ), _CARD_TEXT_FIELDS)
