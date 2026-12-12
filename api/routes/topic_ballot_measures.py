"""
Statewide ballot measures on a topic (#2105): how voters decided, and what is on the ballot next.

``GET /api/topics/{topic}/ballot-measures?state=&limit=``
    Statewide measures tied to the topic by the curated keyword rules in dbt (``public.ballot_measure_topic_link``),
    with the result from ``public.ballot_measure_result`` (NCSL Statewide Ballot Measures Database). Each measure
    carries the term that tied it to the topic (``matched_term``), so the page can show why it is listed.

    This is a separate signal from what was said at meetings. The page shows it beside the meeting map, never blended
    into the map colours: a few speakers at a meeting and a statewide electorate are not the same evidence.

    ``status`` reads the mart's ``ballot_status`` (#2172). When that column is not published yet it is derived here
    from the result and the election date:
    ``passed`` / ``failed`` when a result is loaded; ``upcoming`` when there is no result and the election is today or
    later (or the year is this year or later and the date is unknown); otherwise ``result_not_loaded`` (an old measure
    whose result our copy of the NCSL export does not carry). A missing result is never shown as a pass or a fail.

``{topic}`` is the topic's slug (``homelessness-and-shelters``) or numeric id. Years go on the wire as strings, dates
as ISO strings. A relation that is not published yet answers 200 with ``available: false``.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

#: The database every row comes from; each measure links here when the row has no page of its own.
NCSL_SOURCE_NAME = "NCSL Statewide Ballot Measures Database"
NCSL_SOURCE_URL = "https://www.ncsl.org/elections-and-campaigns/statewide-ballot-measures-database"
#: Most measures one call returns (the counts are always the whole scope's).
MAX_MEASURES = 100

Status = Literal["passed", "failed", "upcoming", "result_not_loaded"]
STATUSES: tuple[Status, ...] = ("passed", "failed", "upcoming", "result_not_loaded")


class BallotMeasure(BaseModel):
    ballot_measure_result_id: str
    state_code: str
    state: str | None = None
    election_year: str | None = None
    election_date: str | None = None
    measure_title: str
    measure_summary: str | None = None
    measure_type: str | None = None
    ballot_label: str | None = None
    status: Status
    passed: bool | None = None
    yes_share: float | None = None
    matched_term: str
    source_url: str
    source_name: str
    source_scraped_at: str | None = None


class BallotCounts(BaseModel):
    passed: int = 0
    failed: int = 0
    upcoming: int = 0
    result_not_loaded: int = 0


class TopicBallotMeasures(BaseModel):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    state: str | None = None
    available: bool = False
    total: int = 0
    counts: BallotCounts = BallotCounts()
    states_with_measures: int = 0
    measures: list[BallotMeasure] = []
    match_evidence: str = (
        "Tied to this topic when a curated term appears in the measure's title or summary; each measure names its term."
    )
    source_name: str = NCSL_SOURCE_NAME
    source_url: str = NCSL_SOURCE_URL
    #: ISO timestamp of the newest NCSL scrape behind the measures; None when the table does not carry one.
    last_updated: str | None = None


_TOPIC_SQL = """
    SELECT topic_id, query_id
    FROM civicsearch_topic
    WHERE query_id = $1::text OR topic_id::text = $1::text
    LIMIT 1
"""

# $1 topic_id, $2 state (or null). One row per measure; a measure two terms tied keeps the first term alphabetically.
_MEASURES_SQL_TEMPLATE = """
    SELECT DISTINCT ON (r.ballot_measure_result_id)
           r.ballot_measure_result_id, r.state_code, r.state, r.election_year, r.election_date,
           r.measure_title, r.measure_summary, r.measure_type, r.ballot_label, r.passed, r.yes_share,
           r.source_url, l.matched_term{extra}
    FROM ballot_measure_topic_link l
    JOIN ballot_measure_result r USING (ballot_measure_result_id)
    WHERE l.topic_id = $1::int
      AND ($2::text IS NULL OR r.state_code = $2::text)
    ORDER BY r.ballot_measure_result_id, l.matched_term
"""
# Preferred: the mart's own status and scrape time (#2172). Fallback: the columns every copy of the mart has.
_MEASURES_SQL = _MEASURES_SQL_TEMPLATE.format(extra=", r.ballot_status, r.source_scraped_at")
_MEASURES_SQL_LEGACY = _MEASURES_SQL_TEMPLATE.format(extra="")


def measure_status(
    passed: bool | None,
    election_date: date | None,
    election_year: int | None,
    today: date,
    ballot_status: str | None = None,
) -> Status:
    """The mart's ``ballot_status`` when present; else passed / failed, and upcoming only before the election."""
    if ballot_status in STATUSES:
        return ballot_status  # type: ignore[return-value]
    if passed is True:
        return "passed"
    if passed is False:
        return "failed"
    if election_date is not None:
        return "upcoming" if election_date >= today else "result_not_loaded"
    if election_year is not None and election_year >= today.year:
        return "upcoming"
    return "result_not_loaded"


def _order_key(m: BallotMeasure) -> tuple[int, int, str]:
    """Upcoming first (soonest year first), then decided and unloaded measures, newest first."""
    year = int(m.election_year) if m.election_year else 0
    if m.status == "upcoming":
        return (0, year, m.measure_title)
    return (1, -year, m.measure_title)


def shape_measures(rows: list[dict[str, Any]], today: date) -> list[BallotMeasure]:
    out: list[BallotMeasure] = []
    for r in rows:
        title = (r.get("measure_title") or "").strip()
        term = (r.get("matched_term") or "").strip()
        if not title or not term or not r.get("state_code"):
            continue  # never list a measure we cannot name or explain
        year = r.get("election_year")
        share = r.get("yes_share")
        out.append(
            BallotMeasure(
                ballot_measure_result_id=str(r["ballot_measure_result_id"]),
                state_code=r["state_code"],
                state=_state_name(r.get("state"), r["state_code"]),
                election_year=str(year) if year is not None else None,
                election_date=_iso(r.get("election_date")),
                measure_title=title,
                measure_summary=r.get("measure_summary"),
                measure_type=r.get("measure_type"),
                ballot_label=r.get("ballot_label"),
                status=measure_status(r.get("passed"), r.get("election_date"), year, today, r.get("ballot_status")),
                passed=r.get("passed"),
                yes_share=float(share) if share is not None else None,
                matched_term=term,
                source_url=r.get("source_url") or NCSL_SOURCE_URL,
                source_name=NCSL_SOURCE_NAME,
                source_scraped_at=_iso(r.get("source_scraped_at")),
            )
        )
    out.sort(key=_order_key)
    return out


@router.get("/{topic}/ballot-measures", response_model=TopicBallotMeasures)
async def topic_ballot_measures(
    topic: str = Path(..., description="Topic slug or numeric id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    limit: int = Query(20, ge=1, le=MAX_MEASURES, description="Measures returned (1..100); counts cover the scope."),
) -> TopicBallotMeasures:
    key = _topic_key(topic)
    state_code = _state_code(state)
    with tracer.start_as_current_span("topic-ballot-measures") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        empty = TopicBallotMeasures(topic_slug=key, state_code=state_code, state=_state_name(None, state_code))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                try:
                    rows = [dict(r) for r in await conn.fetch(_MEASURES_SQL, t["topic_id"], state_code)]
                except asyncpg.exceptions.UndefinedColumnError:
                    logger.warning("ballot_status / source_scraped_at not published yet; deriving status from the date")
                    rows = [dict(r) for r in await conn.fetch(_MEASURES_SQL_LEGACY, t["topic_id"], state_code)]
        except HTTPException:
            raise
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("ballot measures not published yet ({})", e)
            return empty
        except Exception as exc:
            logger.exception("topic ballot measures failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Ballot measures are unavailable right now.") from exc

        measures = shape_measures(rows, date.today())
        counts = BallotCounts(**{s: sum(1 for m in measures if m.status == s) for s in STATUSES})
        span.set_attribute("topics.ballot_measures_total", len(measures))
        scraped = [r["source_scraped_at"] for r in rows if r.get("source_scraped_at") is not None]
        last_updated = _iso(max(scraped)) if scraped else None
        return TopicBallotMeasures(
            topic_id=t["topic_id"],
            topic_slug=t["query_id"] or key,
            state_code=state_code,
            state=empty.state,
            available=True,
            total=len(measures),
            counts=counts,
            states_with_measures=len({m.state_code for m in measures}),
            measures=measures[:limit],
            last_updated=last_updated,
        )
