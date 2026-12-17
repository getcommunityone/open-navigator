"""Where an old link to a meeting topic now opens (#4282).

Search used to link topic results to ``/topics/{event_topic_id}``, which never had a page. Search now links straight to
the topic's decision or meeting; this answers the same question for links already saved or shared.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import (
    TOPIC_HAS_DECISION_SQL,
    get_db_pool,
    topic_page_url,
)

router = APIRouter(prefix="/event-topic", tags=["topics"])

tracer = trace.get_tracer(__name__)

_TOPIC_SQL = f"""
    SELECT t.event_topic_id, t.analysis_id, {TOPIC_HAS_DECISION_SQL} AS has_decision
    FROM event_topic t
    WHERE t.event_topic_id = $1
    LIMIT 1
"""


class EventTopicLink(BaseModel):
    """The in-site page a meeting topic opens."""

    event_topic_id: str
    url: str


@router.get("/{event_topic_id}", response_model=EventTopicLink)
async def get_event_topic_link(event_topic_id: str) -> EventTopicLink:
    """The decision or meeting page for one meeting topic; 404 when the id is unknown."""
    with tracer.start_as_current_span("event-topic-link") as span:
        span.set_attribute("topic.event_topic_id", event_topic_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(_TOPIC_SQL, event_topic_id)
        except Exception as e:
            span.record_exception(e)
            logger.error("Topic link error for {}: {}", event_topic_id, e)
            raise HTTPException(status_code=500, detail="Failed to look up the topic") from e
        url = topic_page_url(row["event_topic_id"], row["analysis_id"], row["has_decision"]) if row else None
        span.set_attribute("topic.found", url is not None)
        if url is None:
            raise HTTPException(status_code=404, detail="No meeting topic has this id")
        return EventTopicLink(event_topic_id=event_topic_id, url=url)
