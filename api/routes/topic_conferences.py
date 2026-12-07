"""
Conferences on a topic (#2189): homelessness and housing conferences, for a map and a list.

``GET /api/topics/{topic}/conferences?state=&include_past=``
    Conferences tied to the topic (``public.conference_topic_link``) from ``public.conference``, which is loaded daily
    from the CoC Alliance list (#2181). From today on unless ``include_past``, soonest first. A state filter keeps the
    state's conferences plus the national ones (anyone can go to those). Each conference links its organizer's site and
    credits CoC Alliance as the source. ``unmapped`` names the ones with no coordinates (city not posted).

``{topic}`` is the topic's slug or numeric id. Dates go on the wire as ISO strings. A relation that is not published
yet answers 200 with ``available: false``.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)


class Conference(BaseModel):
    conference_id: str
    conference_name: str
    organizer_name: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    venue_name: str | None = None
    city: str | None = None
    state_code: str | None = None
    state: str | None = None
    scope: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    website_url: str | None = None
    source_url: str
    source_name: str


class TopicConferences(BaseModel):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    state: str | None = None
    available: bool = False
    total: int = 0
    unmapped: list[str] = []
    conferences: list[Conference] = []
    source_name: str | None = None
    source_url: str | None = None
    last_updated: str | None = None


_TOPIC_SQL = "SELECT topic_id, query_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

# $1 topic_id, $2 state (or null), $3 include_past.
_CONFERENCES_SQL = """
    SELECT c.conference_id, c.conference_name, c.organizer_name, c.start_date, c.end_date, c.venue_name, c.city,
           c.state_code, c.state, c.scope, c.latitude, c.longitude, c.website_url, c.source_url, c.source_name,
           c.scraped_at
    FROM conference_topic_link l
    JOIN conference c USING (conference_id)
    WHERE l.topic_id = $1::int
      AND ($3::boolean OR coalesce(c.end_date, c.start_date) >= current_date)
      AND ($2::text IS NULL OR c.state_code = $2::text OR c.scope = 'national')
    ORDER BY c.start_date, c.conference_name
"""


def shape_conferences(rows: list[dict[str, Any]]) -> list[Conference]:
    out: list[Conference] = []
    for r in rows:
        if not r.get("conference_name") or not r.get("source_url"):
            continue  # never list a conference we cannot name or credit
        lat, lon = r.get("latitude"), r.get("longitude")
        out.append(
            Conference(
                conference_id=str(r["conference_id"]),
                conference_name=r["conference_name"],
                organizer_name=r.get("organizer_name"),
                start_date=_iso(r.get("start_date")),
                end_date=_iso(r.get("end_date")),
                venue_name=r.get("venue_name"),
                city=r.get("city"),
                state_code=r.get("state_code"),
                state=_state_name(r.get("state"), r.get("state_code")),
                scope=r.get("scope"),
                latitude=float(lat) if lat is not None else None,
                longitude=float(lon) if lon is not None else None,
                website_url=r.get("website_url"),
                source_url=r["source_url"],
                source_name=r.get("source_name") or "CoC Alliance",
            )
        )
    return out


@router.get("/{topic}/conferences", response_model=TopicConferences)
async def topic_conferences(
    topic: str = Path(..., description="Topic slug or numeric id."),
    state: str | None = Query(None, description="Optional 2-letter state code; national conferences are kept."),
    include_past: bool = Query(False, description="Include conferences that have ended."),
) -> TopicConferences:
    key = _topic_key(topic)
    state_code = _state_code(state)
    with tracer.start_as_current_span("topic-conferences") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        empty = TopicConferences(topic_slug=key, state_code=state_code, state=_state_name(None, state_code))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                rows = [dict(r) for r in await conn.fetch(_CONFERENCES_SQL, t["topic_id"], state_code, include_past)]
        except HTTPException:
            raise
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("topic conferences: relation not published yet ({})", e)
            return empty
        except Exception as exc:
            logger.exception("topic conferences failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Conferences are unavailable right now.") from exc

        confs = shape_conferences(rows)
        span.set_attribute("topics.conferences", len(confs))
        scraped = [r["scraped_at"] for r in rows if r.get("scraped_at") is not None]
        return TopicConferences(
            topic_id=t["topic_id"],
            topic_slug=t["query_id"] or key,
            state_code=state_code,
            state=empty.state,
            available=True,
            total=len(confs),
            unmapped=[c.conference_name for c in confs if c.latitude is None or c.longitude is None],
            conferences=confs,
            source_name=confs[0].source_name if confs else None,
            source_url=confs[0].source_url if confs else None,
            last_updated=_iso(max(scraped)) if scraped else None,
        )
