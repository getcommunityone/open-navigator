"""
What the checked Claude meeting reads found on a topic's questions, per county or per state (#3077).

``GET /api/topics/{topic}/question-readings?state=&question=``
    The home topic map's Comments layer and Question menu. Read from the Pass 2 marts (#3076):
    ``public.topic_question`` (the topic's sub-questions, in order), ``public.topic_place_reading`` (counts per
    government) and ``public.meeting_reading_side`` (the quotes behind them, name-filtered in dbt, #3085), with
    ``public.topic_place_meeting`` for the meetings our transcripts found on the topic and
    ``public.jurisdiction_county_crosswalk`` to place a city or town in its county.

    - ``state`` given: one area per county of the state (a county government under its own geoid, a city or town under
      the county the crosswalk puts it in); a government with no county is counted in ``unplaced``.
    - no ``state``: one area per state.
    - ``question``: a sub-question slug of the topic, or ``all``. Absent: the topic's question on which the public took a
      side in the most meetings in the scope (``default_reason`` ``most_sides``), else ``all`` (``no_sides``).

    Counts are MEETINGS (``public_for`` = meetings where the public took only the for side, ``public_against`` only the
    against side, ``public_both`` both), except ``*_speakers_*``, which count (meeting, speaker) pairs. ``meetings_read``
    is the meetings read at the area's governments that are ON the topic (tied to it by our transcripts, or with a Pass 2
    side or vote on it; #3157); ``meetings_found`` is every meeting found on the topic at all of the area's governments
    (our transcripts' ties plus the read meetings only Pass 2 found), so read is never more than found. The home map
    does not print ``meetings_found`` (#3176): its one count of meetings on the topic is ``topic_meeting_year``, the
    card's and the map's (``/caption-facts``, ``/places``), so the screen never shows two totals. Votes
    are on ``all`` only. Under ``all`` the questions point different ways (for one can be against another), so
    ``sides_comparable`` is false and a map must not colour for or against from it.

    Never Jev: nothing here reads the Jev readings (#3044). Built only from our own meetings. Counts belong to one load
    of the reads, not a period (CLAUDE.md, "Trends Are Shares"): they are never compared across places as a trend.
"""

from __future__ import annotations

from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key

router = APIRouter(prefix="/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

ALL = "all"
#: Quotes returned per area: the hover card steps through them.
QUOTES_PER_AREA = 5

_COUNT_FIELDS = (
    "meetings_read", "meetings_found", "public_for", "public_against", "public_both", "public_speakers_for",
    "public_speakers_against", "official_speakers_for", "official_speakers_against",
)  # fmt: skip


class QuestionRef(BaseModel):
    slug: str
    label: str


class ReadQuote(BaseModel):
    """One side a speaker took, as the read found it: the served quote (name-filtered in dbt, #3085) and the second it
    starts at, so the meeting can be opened there."""

    video_id: str
    video_url: str | None = None
    start_seconds: int | None = None
    proposition_slug: str
    side: Literal["for", "against"]
    speaker_group: str
    speaker_display: str | None = None
    quote: str
    jurisdiction_name: str | None = None


class ReadCounts(BaseModel):
    meetings_read: int = Field(
        0,
        description="Meetings read at the area's governments that are on the topic (never more than meetings_found).",
    )
    meetings_found: int = Field(
        0,
        description="Meetings found on the topic (transcript ties plus Pass 2 finds), at all of the area's governments.",
    )
    public_for: int = Field(
        0,
        description="Meetings where the public took only the for side of the question.",
    )
    public_against: int = Field(
        0, description="Meetings where the public took only the against side."
    )
    public_both: int = Field(
        0, description="Meetings where the public took both sides."
    )
    public_speakers_for: int = 0
    public_speakers_against: int = 0
    official_speakers_for: int = 0
    official_speakers_against: int = 0
    votes_passed: int | None = Field(
        None,
        description="Votes on items of the topic that passed (all questions only).",
    )
    votes_failed: int | None = None


class ReadArea(ReadCounts):
    area_id: str = Field(
        ...,
        description="County geoid (5 digits) with a state, else the 2-letter state code.",
    )
    name: str | None = None
    governments: list[str] = Field(
        default_factory=list,
        description="Governments read here, most meetings read first.",
    )
    quotes: list[ReadQuote] = Field(default_factory=list)


class TopicQuestionReadings(BaseModel):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    state: str | None = None
    area_level: Literal["county", "state"]
    available: bool = False
    question: str = ALL
    question_label: str | None = None
    default_reason: Literal["explicit", "most_sides", "no_sides"] = "explicit"
    sides_comparable: bool = False
    questions: list[QuestionRef] = []
    totals: ReadCounts = ReadCounts()
    unplaced: ReadCounts = ReadCounts()
    areas: list[ReadArea] = []
    loaded_at: str | None = None


_TOPIC_SQL = "SELECT topic_id, query_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

_QUESTIONS_SQL = """
    SELECT proposition_slug, label FROM topic_question WHERE topic_id = $1 ORDER BY display_order, proposition_slug
"""

# $1 topic_id, $2 state (or null). Meetings where the public took a side, per question, in the scope.
_SIDED_SQL = """
    SELECT proposition_slug,
           sum(meetings_public_for + meetings_public_against + meetings_public_mixed)::int AS sided
    FROM topic_place_reading
    WHERE topic_id = $1 AND proposition_slug <> 'all' AND ($2::text IS NULL OR state_code = $2::text)
    GROUP BY proposition_slug
"""

# The area a government counts toward: its county (a county under its own geoid, a city or town by the crosswalk) when
# $2 names a state, else its state. $1 topic_id, $2 state (or null), $3 question slug.
_AREA = """
    CASE WHEN $2::text IS NULL THEN {a}.state_code
         WHEN {a}.jurisdiction_type = 'county' THEN {a}.geoid
         WHEN {a}.jurisdiction_type IN ('city', 'town', 'municipality') THEN x.county_fips
    END
"""

# Meetings found on the topic per government (#3157): topic_place_meeting's, or, where the meetings were read,
# topic_place_reading's meetings_discussed, which also counts the meetings only Pass 2 found, so read <= found.
_FOUND_PLACES = """(
    SELECT coalesce(r.topic_id, m.topic_id) AS topic_id, coalesce(r.jurisdiction_id, m.jurisdiction_id) AS jurisdiction_id,
           coalesce(r.state_code, m.state_code) AS state_code, coalesce(r.jurisdiction_type, m.jurisdiction_type) AS jurisdiction_type,
           coalesce(r.geoid, m.geoid) AS geoid, coalesce(r.meetings_discussed, m.meetings) AS meetings
    FROM topic_place_meeting m
    FULL JOIN (SELECT * FROM topic_place_reading WHERE proposition_slug = 'all') r
      ON r.topic_id = m.topic_id AND r.jurisdiction_id = m.jurisdiction_id
)"""

_AREAS_SQL = (
    """
    WITH base AS (
        SELECT r.jurisdiction_id, r.jurisdiction_name, r.meetings_read, r.votes_passed, r.votes_failed, r.loaded_at,
               """
    + _AREA.format(a="r")
    + """ AS area_id
        FROM topic_place_reading r
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
        WHERE r.topic_id = $1 AND r.proposition_slug = 'all' AND ($2::text IS NULL OR r.state_code = $2::text)
    ),
    q AS (
        SELECT jurisdiction_id, meetings_public_for, meetings_public_against, meetings_public_mixed,
               speakers_public_for, speakers_public_against, speakers_official_for, speakers_official_against
        FROM topic_place_reading
        WHERE topic_id = $1 AND proposition_slug = $3 AND ($2::text IS NULL OR state_code = $2::text)
    ),
    read AS (
        SELECT b.area_id,
               sum(b.meetings_read)::int AS meetings_read,
               coalesce(sum(q.meetings_public_for), 0)::int AS public_for,
               coalesce(sum(q.meetings_public_against), 0)::int AS public_against,
               coalesce(sum(q.meetings_public_mixed), 0)::int AS public_both,
               coalesce(sum(q.speakers_public_for), 0)::int AS public_speakers_for,
               coalesce(sum(q.speakers_public_against), 0)::int AS public_speakers_against,
               coalesce(sum(q.speakers_official_for), 0)::int AS official_speakers_for,
               coalesce(sum(q.speakers_official_against), 0)::int AS official_speakers_against,
               sum(b.votes_passed)::int AS votes_passed,
               sum(b.votes_failed)::int AS votes_failed,
               array_agg(b.jurisdiction_name ORDER BY b.meetings_read DESC, b.jurisdiction_name) AS governments,
               max(b.loaded_at) AS loaded_at
        FROM base b
        LEFT JOIN q ON q.jurisdiction_id = b.jurisdiction_id
        GROUP BY b.area_id
    ),
    found AS (
        SELECT """
    + _AREA.format(a="p")
    + """ AS area_id, sum(p.meetings)::int AS meetings_found
        FROM """
    + _FOUND_PLACES
    + """ p
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = p.geoid AND x.state_code = p.state_code
        WHERE p.topic_id = $1 AND ($2::text IS NULL OR p.state_code = $2::text)
        GROUP BY 1
    )
    SELECT r.*, coalesce(f.meetings_found, 0)::int AS meetings_found
    FROM read r
    LEFT JOIN found f ON f.area_id IS NOT DISTINCT FROM r.area_id
"""
)

# Meetings found on the topic in the whole scope (every government, read or not).
_FOUND_SQL = (
    """
    SELECT coalesce(sum(meetings), 0)::int FROM """
    + _FOUND_PLACES
    + """ p
    WHERE topic_id = $1 AND ($2::text IS NULL OR state_code = $2::text)
"""
)

# The quotes behind the counts: public speakers' for and against sides on the question ($3; under all, on any of the
# topic's questions, $4), served text only, at most QUOTES_PER_AREA per area, ordered by meeting and second.
_QUOTES_SQL = (
    """
    WITH s AS (
        SELECT s.video_id, s.video_url, s.start_seconds, s.proposition_slug, s.side, s.speaker_group,
               s.speaker_display, s.quote_served AS quote, r.jurisdiction_name, s.loaded_at,
               """
    + _AREA.format(a="r")
    + """ AS area_id
        FROM meeting_reading_side s
        JOIN (SELECT DISTINCT jurisdiction_id, jurisdiction_name, jurisdiction_type, geoid, state_code
              FROM topic_place_reading WHERE topic_id = $1) r ON r.jurisdiction_id = s.jurisdiction_id
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
        WHERE s.side IN ('for', 'against') AND s.speaker_group = 'public' AND s.quote_served IS NOT NULL
          AND ($2::text IS NULL OR s.state_code = $2::text)
          AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))
    )
    SELECT * FROM (
        SELECT s.*, row_number() OVER (PARTITION BY s.area_id ORDER BY s.video_id, s.start_seconds NULLS LAST) AS n
        FROM s
    ) t WHERE n <= """
    + str(QUOTES_PER_AREA)
    + """
"""
)


def pick_question(
    asked: str | None, slugs: list[str], sided: dict[str, int]
) -> tuple[str, str]:
    """(question, default_reason). An asked slug must be the topic's own (or ``all``); with none asked, the question on
    which the public took a side in the most meetings in scope (ties go to the menu's order), else ``all``."""
    if asked:
        if asked != ALL and asked not in slugs:
            raise HTTPException(
                status_code=422, detail="question is not one of this topic's questions."
            )
        return asked, "explicit"
    best = max(slugs, key=lambda s: (sided.get(s, 0), -slugs.index(s)), default=None)
    if best is not None and sided.get(best, 0) > 0:
        return best, "most_sides"
    return ALL, "no_sides"


def shape_area(
    row: dict[str, Any], quotes: list[dict[str, Any]], question: str
) -> ReadArea:
    counts = {f: int(row.get(f) or 0) for f in _COUNT_FIELDS}
    votes = (
        {
            "votes_passed": row.get("votes_passed"),
            "votes_failed": row.get("votes_failed"),
        }
        if question == ALL
        else {}
    )
    return ReadArea(
        area_id=str(row["area_id"]),
        name=row.get("name"),
        governments=[g for g in (row.get("governments") or []) if g],
        quotes=[
            ReadQuote(**{k: q.get(k) for k in ReadQuote.model_fields}) for q in quotes
        ],
        **counts,
        **{k: (int(v) if v is not None else 0) for k, v in votes.items()},
    )


def sum_counts(rows: list[dict[str, Any]], question: str) -> ReadCounts:
    out = {f: sum(int(r.get(f) or 0) for r in rows) for f in _COUNT_FIELDS}
    if question == ALL:
        out["votes_passed"] = sum(int(r.get("votes_passed") or 0) for r in rows)
        out["votes_failed"] = sum(int(r.get("votes_failed") or 0) for r in rows)
    return ReadCounts(**out)


@router.get("/{topic}/question-readings", response_model=TopicQuestionReadings)
async def topic_question_readings(
    topic: str = Path(..., description="Topic slug or numeric id."),
    state: str | None = Query(
        None, description="2-letter state code: counties of the state. Absent: states."
    ),
    question: str | None = Query(
        None,
        description="A sub-question slug of the topic, or 'all'. Absent: the default.",
    ),
) -> TopicQuestionReadings:
    key = _topic_key(topic)
    state_code = _state_code(state)
    asked = question.strip() if question and question.strip() else None
    level: Literal["county", "state"] = "county" if state_code else "state"
    with tracer.start_as_current_span("topic-question-readings") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        empty = TopicQuestionReadings(
            topic_slug=key,
            state_code=state_code,
            state=_state_name(None, state_code),
            area_level=level,
        )
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                topic_id = int(t["topic_id"])
                empty.topic_id = topic_id
                questions = [
                    QuestionRef(slug=r["proposition_slug"], label=r["label"])
                    for r in await conn.fetch(_QUESTIONS_SQL, topic_id)
                ]
                slugs = [q.slug for q in questions]
                if not questions:
                    if asked and asked != ALL:
                        raise HTTPException(
                            status_code=422, detail="This topic has no read questions."
                        )
                    return empty
                sided = {
                    r["proposition_slug"]: int(r["sided"] or 0)
                    for r in await conn.fetch(_SIDED_SQL, topic_id, state_code)
                }
                chosen, reason = pick_question(asked, slugs, sided)
                rows = [
                    dict(r)
                    for r in await conn.fetch(_AREAS_SQL, topic_id, state_code, chosen)
                ]
                found_total = int(
                    await conn.fetchval(_FOUND_SQL, topic_id, state_code) or 0
                )
                quote_rows = [
                    dict(r)
                    for r in await conn.fetch(
                        _QUOTES_SQL, topic_id, state_code, chosen, slugs
                    )
                ]
        except HTTPException:
            raise
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            # The reads are local until the owner publishes them: a serving copy without them shows the meetings only.
            logger.warning(
                "topic question readings: relation not published yet ({})", e
            )
            return empty
        except Exception as exc:
            logger.exception("topic question readings failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="The meeting reads are unavailable right now."
            ) from exc

        by_area: dict[str | None, list[dict[str, Any]]] = {}
        for q in quote_rows:
            by_area.setdefault(q.get("area_id"), []).append(q)
        placed = [r for r in rows if r.get("area_id")]
        unplaced = [r for r in rows if not r.get("area_id")]
        for r in placed:
            if level == "state":
                r["name"] = _state_name(None, r["area_id"])
        areas = sorted(
            (shape_area(r, by_area.get(r["area_id"], []), chosen) for r in placed),
            key=lambda a: (-a.meetings_read, a.area_id),
        )
        totals = sum_counts(rows, chosen)
        # meetings_found in the totals is the whole scope's, every government included (an area row has only the
        # areas where something was read).
        totals.meetings_found = found_total
        span.set_attribute("topics.read_areas", len(areas))
        loaded = max((r["loaded_at"] for r in rows if r.get("loaded_at")), default=None)
        return TopicQuestionReadings(
            topic_id=topic_id,
            topic_slug=str(t["query_id"] or key),
            state_code=state_code,
            state=_state_name(None, state_code),
            area_level=level,
            available=True,
            question=chosen,
            question_label=next((q.label for q in questions if q.slug == chosen), None),
            default_reason=reason,  # type: ignore[arg-type]
            sides_comparable=chosen != ALL,
            questions=questions,
            totals=totals,
            unplaced=sum_counts(unplaced, chosen),
            areas=areas,
            loaded_at=_iso(loaded),
        )
