"""Quotes for Home's "What people say at meetings" row (#5492) and the page behind it (#5567).

``GET /api/meeting-quotes/home?state=<code>``
``GET /api/meeting-quotes?topic=<slug>&state=<code>&limit=<n>``, or ``&town_id=<id>`` for one town's own governments (#5831)

Both read the same rows by the same rules. The page's list keeps every question of one topic, with the count each side
has on record, so a question with one side says so instead of being dropped.

Reads ``public.meeting_reading_side`` (one row per recording, question, turn and speaker; the read's own served text)
with the topic's name, the question's side labels, the place's name and the meeting's date. Nothing is derived here
beyond the pick.

What a row must pass, all fixed in the query:

* Privacy. Only ``quote_served`` is read: dbt has already dropped a turn flagged for a possible minor or student, an
  illness or a personal case. Home takes only a public speaker's quote that passed the resident allowlist with nothing
  cut (``speaker_group = 'public'`` and ``quote_name_filter = 'kept'``): every capitalised word in it is provably a
  place, a body or a plain word. An official's quote is left out for now, because its filter keeps the names of
  officials and a resident's shortened name ("First L."), and no served column says which official quotes hold none.
  The response carries no speaker name or label.
* A public meeting of a city, town or county (``meeting_reading.is_public_meeting``), never a school district.
* A recording that opens at the quote: a start second and a YouTube id, so not an Open Publica or Facebook copy (their
  pages can't open at a second, and Open Publica's dates aren't trusted).
* A meeting date we hold. A recording is in ``event_meeting`` (read by AI) or in ``place_transcribed_meeting`` (not
  yet); if a refresh ever leaves it in both, the first is used.
* Content safety (AGENTS.md, #4997): no unsafe or strong word (``api.content_safety`` spoken terms), here and again in
  Python.

The pick is balanced (AGENTS.md, "show the record, never a side"). For each question, the newest quote from a speaker
for and the newest from a speaker against make a pair; a question with one side on record makes none. Each topic gives
its newest pair, and the newest ``HOME_TOPICS`` topics are served. Inside a pair the newer quote comes first, so
neither side leads by rule. Each quote carries the question's own label for its side (``topic_question.for_label`` or
``against_label``, the labels the topic pages use), so a reader can see the two sides.
"""

from __future__ import annotations

from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe_speech, safe_speech_sql
from api.privacy_redaction import redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code, _state_name, _topic_key
from api.town_governments import TOWN_ID_HELP, TownGovernments, town_governments

router = APIRouter(prefix="/meeting-quotes", tags=["meeting-quotes"])
tracer = trace.get_tracer(__name__)

#: Topics on Home's row: each gives two quotes, one for and one against.
HOME_TOPICS = 3
#: A quote short enough for a card and long enough to say something.
QUOTE_MIN_CHARS = 40
QUOTE_MAX_CHARS = 160
NO_QUOTES_REASON = "no quotes yet"

_SAFE = safe_speech_sql("s.quote_served")

#: The dates and the rules a quote must pass, shared by Home's row and the topic page.
_SAID_CTES = f"""
WITH event_date AS (
    SELECT e.video_id, max(left(e.meeting_date, 10)::date) AS meeting_date
    FROM event_meeting e
    WHERE e.video_id IS NOT NULL AND e.meeting_date ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}'
    GROUP BY e.video_id
),
place_date AS (
    SELECT p.video_id, max(p.meeting_date) AS meeting_date
    FROM place_transcribed_meeting p
    GROUP BY p.video_id
),
said AS (
    SELECT s.meeting_reading_side_id, s.video_id, s.start_seconds, s.proposition_slug, s.topic_id, s.side,
           s.speaker_group, s.quote_served AS quote, s.jurisdiction_id, s.state_code,
           COALESCE(ed.meeting_date, pd.meeting_date) AS meeting_date
    FROM meeting_reading_side s
    JOIN meeting_reading r ON r.video_id = s.video_id AND r.prompt_version = s.prompt_version
    LEFT JOIN event_date ed ON ed.video_id = s.video_id
    LEFT JOIN place_date pd ON pd.video_id = s.video_id
    WHERE r.is_public_meeting
      AND s.quote_served IS NOT NULL
      AND s.speaker_group = 'public'
      AND s.quote_name_filter = 'kept'
      AND s.side IN ('for', 'against')
      AND s.video_id ~ '^[A-Za-z0-9_-]{{11}}$'
      AND s.start_seconds > 0
      AND s.topic_id IS NOT NULL
      AND length(s.quote_served) BETWEEN {QUOTE_MIN_CHARS} AND {QUOTE_MAX_CHARS}
      AND {_SAFE}
)
"""

# $1 state (or null for every state). A pair is made of two quotes in the same scope, so a state's row is all its own.
HOME_SQL = f"""{_SAID_CTES.rstrip()},
newest AS (
    SELECT d.*, t.name AS topic_name, j.display_name AS jurisdiction_name,
           CASE WHEN d.side = 'for' THEN q.for_label ELSE q.against_label END AS side_label,
           row_number() OVER (
               PARTITION BY d.proposition_slug, d.side
               ORDER BY d.meeting_date DESC, d.video_id, d.start_seconds, d.meeting_reading_side_id
           ) AS n
    FROM said d
    JOIN civicsearch_topic t ON t.topic_id = d.topic_id
    JOIN topic_question q ON q.proposition_slug = d.proposition_slug
    JOIN jurisdictions j ON j.jurisdiction_id = d.jurisdiction_id
    WHERE d.meeting_date IS NOT NULL AND d.meeting_date <= current_date
      AND j.jurisdiction_type IN ('city', 'town', 'county')
      AND nullif(btrim(q.for_label), '') IS NOT NULL AND nullif(btrim(q.against_label), '') IS NOT NULL
      AND ($1::text IS NULL OR d.state_code = $1::text)
),
pair AS (
    SELECT f.proposition_slug, f.topic_id, LEAST(f.meeting_date, a.meeting_date) AS pair_date
    FROM newest f
    JOIN newest a ON a.proposition_slug = f.proposition_slug AND a.side = 'against' AND a.n = 1
    WHERE f.side = 'for' AND f.n = 1
),
topic_pair AS (
    SELECT p.*, row_number() OVER (PARTITION BY p.topic_id ORDER BY p.pair_date DESC, p.proposition_slug) AS in_topic
    FROM pair p
),
shown AS (
    SELECT tp.proposition_slug, row_number() OVER (ORDER BY tp.pair_date DESC, tp.topic_id) AS place
    FROM topic_pair tp
    WHERE tp.in_topic = 1
)
SELECT n.meeting_reading_side_id, n.quote, n.side, n.side_label, n.speaker_group, n.topic_id, n.topic_name,
       n.proposition_slug, n.jurisdiction_id, n.jurisdiction_name, n.state_code, n.meeting_date, n.video_id,
       n.start_seconds
FROM shown sh
JOIN newest n ON n.proposition_slug = sh.proposition_slug AND n.n = 1
WHERE sh.place <= {HOME_TOPICS}
ORDER BY sh.place, n.meeting_date DESC, n.video_id, n.start_seconds, n.meeting_reading_side_id
"""

#: Quotes each side of a question gives the topic page at first, and at most.
TOPIC_QUOTES_DEFAULT = 12
TOPIC_QUOTES_MAX = 60

_TOPIC_SQL = "SELECT topic_id, query_id, name FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

# $1 topic_id, $2 state (or null), $3 quotes a side, $4 a town's own governments (or null, #5831). Newest first, one quote a meeting before any meeting's second, so
# one long hearing doesn't fill a side. ``side_total`` counts every quote the rules let through, shown or not.
TOPIC_SQL = f"""{_SAID_CTES.rstrip()},
placed AS (
    SELECT d.*, j.display_name AS jurisdiction_name, q.label AS question_label, q.for_label, q.against_label,
           q.display_order,
           row_number() OVER (
               PARTITION BY d.proposition_slug, d.side, d.video_id ORDER BY d.start_seconds, d.meeting_reading_side_id
           ) AS in_meeting,
           count(*) OVER (PARTITION BY d.proposition_slug, d.side)::int AS side_total
    FROM said d
    JOIN topic_question q ON q.proposition_slug = d.proposition_slug
    JOIN jurisdictions j ON j.jurisdiction_id = d.jurisdiction_id
    WHERE d.topic_id = $1 AND ($2::text IS NULL OR d.state_code = $2::text)
      AND ($4::text[] IS NULL OR d.jurisdiction_id = ANY($4::text[]))
      AND d.meeting_date IS NOT NULL AND d.meeting_date <= current_date
      AND j.jurisdiction_type IN ('city', 'town', 'county')
      AND nullif(btrim(q.for_label), '') IS NOT NULL AND nullif(btrim(q.against_label), '') IS NOT NULL
),
ranked AS (
    SELECT p.*, row_number() OVER (
               PARTITION BY p.proposition_slug, p.side
               ORDER BY p.in_meeting, p.meeting_date DESC, p.video_id, p.start_seconds, p.meeting_reading_side_id
           ) AS n
    FROM placed p
)
SELECT r.meeting_reading_side_id, r.quote, r.side, r.speaker_group, r.proposition_slug, r.question_label, r.for_label,
       r.against_label, r.jurisdiction_id, r.jurisdiction_name, r.state_code, r.meeting_date, r.video_id,
       r.start_seconds, r.side_total
FROM ranked r
WHERE r.n <= $3
ORDER BY r.display_order, r.proposition_slug, r.side, r.n
"""


class HomeQuote(BaseModel):
    """One thing a public speaker said at a public meeting, as the read served it. The speaker is not named."""

    #: The source row in ``meeting_reading_side``.
    meeting_reading_side_id: str
    quote: str
    side: Literal["for", "against"]
    #: The question's own words for that side, e.g. "Wants the cameras" (``topic_question``).
    side_label: str
    speaker_group: Literal["public"]
    topic_id: int
    topic_name: str
    proposition_slug: str
    jurisdiction_id: str
    jurisdiction_name: str
    state_code: str | None = None
    #: ISO date of the meeting.
    meeting_date: str
    video_id: str
    #: The second of the recording the quote starts at.
    start_seconds: int


class HomeQuotesResponse(BaseModel):
    """Home's quotes, in pairs: for each topic, one speaker for and one against. ``reason`` says why there are none."""

    items: list[HomeQuote]
    reason: str | None = None
    state_code: str | None = Field(
        None,
        description="The state every quote is from; null when they are from across the country, also when the state asked for has no topic with both sides on record.",
    )


class TopicQuote(BaseModel):
    """One quote on the topic page: Home's fields, without the topic the response already names. No speaker name."""

    meeting_reading_side_id: str
    quote: str
    side: Literal["for", "against"]
    #: The question's own words for that side (``topic_question``).
    side_label: str
    jurisdiction_id: str
    jurisdiction_name: str
    state_code: str | None = None
    meeting_date: str = Field(description="ISO date of the meeting.")
    video_id: str
    start_seconds: int = Field(description="The second of the recording the quote starts at.")


class QuestionQuotes(BaseModel):
    """One question's quotes by side. A side with none on record is an empty list, never left out."""

    proposition_slug: str
    label: str
    for_label: str
    against_label: str
    for_total: int = Field(0, description="Quotes on record for, in scope; for_quotes holds the newest of them.")
    against_total: int = Field(0, description="Quotes on record against, in scope.")
    for_quotes: list[TopicQuote] = Field(default_factory=list)
    against_quotes: list[TopicQuote] = Field(default_factory=list)


class TopicQuotesResponse(BaseModel):
    """A topic's quotes from public speakers, by question: the ones with both sides on record first."""

    topic_slug: str
    topic_name: str
    state_code: str | None = None
    state: str | None = None
    town: TownGovernments | None = Field(None, description="With town_id: the town and the governments read (#5831).")
    questions: list[QuestionQuotes]
    reason: str | None = Field(None, description="Why there are none; null when there are quotes.")


def servable(row: asyncpg.Record | dict) -> bool:
    """The Python half of the rules: a public speaker's quote with no unsafe word. SQL applies the same two first."""
    return row["speaker_group"] == "public" and not is_unsafe_speech(row["quote"])


def balanced(rows: list[asyncpg.Record] | list[dict]) -> list:
    """Rows whose question still has both a for and an against quote; a pair that lost one side is dropped whole."""
    sides: dict[str, set[str]] = {}
    for r in rows:
        sides.setdefault(r["proposition_slug"], set()).add(r["side"])
    return [r for r in rows if sides[r["proposition_slug"]] == {"for", "against"}]


async def _home_pairs(conn: asyncpg.Connection, state: str | None) -> list:
    """One scope's rows after the second check in Python (AGENTS.md, "Content safety"). A pair that loses a side is
    dropped whole, so the row never shows one side of a question alone."""
    rows = await conn.fetch(HOME_SQL, state)
    safe = [r for r in rows if servable(r)]
    if len(safe) != len(rows):
        logger.warning(
            "meeting quotes: the Python check dropped {} row(s) the query let through",
            len(rows) - len(safe),
        )
    return balanced(safe)


@router.get("/home", response_model=HomeQuotesResponse)
async def home_quotes(
    state: str | None = Query(None, description="2-letter state code: this state's own quotes, when it has any."),
) -> HomeQuotesResponse:
    """Quotes for Home's "What people say at meetings" row: for each of the newest topics with both sides on record,
    the newest served quote from a public speaker for and the newest from one against, on the same question. The
    speaker is not named. With ``state``, that state's own; a state with no topic that has both sides gets the whole
    country's, and ``state_code`` says which it was (#5633). An empty list, with ``reason``, when there are none."""
    code = _state_code(state)
    with tracer.start_as_current_span("meeting-quotes-home") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                kept = await _home_pairs(conn, code)
                if not kept and code:
                    code = None
                    kept = await _home_pairs(conn, None)
        except (asyncpg.UndefinedTableError, asyncpg.UndefinedColumnError) as exc:
            # A serving copy that hasn't published the read yet: no quotes, not an error.
            logger.warning("meeting quotes: a table isn't published yet: {}", exc)
            return HomeQuotesResponse(items=[], reason=NO_QUOTES_REASON)
        except Exception as exc:
            logger.exception("meeting quotes for home failed")
            span.record_exception(exc)
            # A failed read is not "no quotes" (#816).
            raise HTTPException(
                status_code=503, detail="Quotes are unavailable right now."
            ) from exc

        span.set_attribute("meeting_quotes.items", len(kept))
        items = [
            HomeQuote(
                meeting_reading_side_id=r["meeting_reading_side_id"],
                quote=r["quote"],
                side=r["side"],
                side_label=r["side_label"],
                speaker_group=r["speaker_group"],
                topic_id=r["topic_id"],
                topic_name=r["topic_name"],
                proposition_slug=r["proposition_slug"],
                jurisdiction_id=r["jurisdiction_id"],
                jurisdiction_name=r["jurisdiction_name"],
                state_code=r["state_code"],
                meeting_date=r["meeting_date"].isoformat(),
                video_id=r["video_id"],
                start_seconds=int(r["start_seconds"]),
            )
            for r in kept
        ]
        return HomeQuotesResponse(
            items=items, reason=None if items else NO_QUOTES_REASON, state_code=code
        )


def by_question(rows: list[asyncpg.Record] | list[dict]) -> list[QuestionQuotes]:
    """The safe rows grouped by question. Questions with both sides on record come first, then the most quotes."""
    groups: dict[str, QuestionQuotes] = {}
    for r in rows:
        if not servable(r):
            continue
        q = groups.setdefault(
            r["proposition_slug"],
            QuestionQuotes(
                proposition_slug=r["proposition_slug"],
                label=r["question_label"],
                for_label=r["for_label"],
                against_label=r["against_label"],
            ),
        )
        is_for = r["side"] == "for"
        if is_for:
            q.for_total = int(r["side_total"])
        else:
            q.against_total = int(r["side_total"])
        (q.for_quotes if is_for else q.against_quotes).append(
            TopicQuote(
                meeting_reading_side_id=r["meeting_reading_side_id"],
                quote=r["quote"],
                side=r["side"],
                side_label=q.for_label if is_for else q.against_label,
                jurisdiction_id=r["jurisdiction_id"],
                jurisdiction_name=r["jurisdiction_name"],
                state_code=r["state_code"],
                meeting_date=r["meeting_date"].isoformat(),
                video_id=r["video_id"],
                start_seconds=int(r["start_seconds"]),
            )
        )
    return sorted(
        groups.values(),
        key=lambda q: (not (q.for_quotes and q.against_quotes), -(q.for_total + q.against_total)),
    )


@router.get("", response_model=TopicQuotesResponse)
async def topic_quotes(
    topic: str = Query(..., max_length=80, description="Topic slug or numeric id."),
    state: str | None = Query(None, description="2-letter state code. Absent: every state."),
    town_id: str | None = Query(None, description=TOWN_ID_HELP),
    limit: int = Query(TOPIC_QUOTES_DEFAULT, ge=1, le=TOPIC_QUOTES_MAX, description="Quotes for each side of a question."),
) -> TopicQuotesResponse:
    """What public speakers said on one topic (#5567), by question and side, newest first, by Home's own rules: the
    speaker is not named, and each quote opens at its second. A question with one side on record is kept, with the other
    side's list empty, so the page can say so. An empty list, with ``reason``, when there are none."""
    key = _topic_key(topic)
    state_code = _state_code(state)
    with tracer.start_as_current_span("meeting-quotes-topic") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        rows: list = []
        town: TownGovernments | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                try:
                    ids: list[str] | None = None
                    if town_id and town_id.strip():
                        own = await town_governments(conn, town_id)
                        town, ids, state_code = own.served, own.ids, own.served.state_code
                    rows = await conn.fetch(TOPIC_SQL, t["topic_id"], state_code, limit, ids)
                except (asyncpg.UndefinedTableError, asyncpg.UndefinedColumnError) as exc:
                    logger.warning("meeting quotes: a table isn't published yet: {}", exc)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("meeting quotes for a topic failed")
            span.record_exception(exc)
            # A failed read is not "no quotes" (#816).
            raise HTTPException(status_code=503, detail="Quotes are unavailable right now.") from exc
        questions = by_question(rows)
        span.set_attribute("meeting_quotes.questions", len(questions))
        return await redact_response(
            TopicQuotesResponse(
                topic_slug=str(t["query_id"] or key),
                topic_name=t["name"],
                state_code=state_code,
                state=_state_name(None, state_code),
                town=town,
                questions=questions,
                reason=None if questions else NO_QUOTES_REASON,
            )
        )
