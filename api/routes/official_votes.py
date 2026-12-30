"""How a place's officials voted (#5632): ``GET /api/places/{jurisdiction_id}/official-votes``.

Reads ``public.meeting_roll_call_item`` (one row per recorded vote), ``meeting_roll_call`` (one row per official's vote)
and ``meeting_roll_call_topic``. Each vote is as the government's own record gives it. No official gets a total, a score
or a rank, and nothing is filled in from a count: a vote whose record names no one says so (``names_known``).

Titles pass the same privacy step as the place's decisions. Information and research only.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api import topic_registry
from api.place_scope import clean_place_id
from api.privacy_redaction import (
    OfficialsSnapshot,
    current_officials_snapshot,
    ensure_officials,
    redact_text,
)
from api.routes.search_postgres import _internal_meeting_url, get_db_pool

router = APIRouter(tags=["meetings"])
tracer = trace.get_tracer(__name__)

Vote = Literal["yes", "no", "abstain", "absent", "recused"]
SOURCE_LABELS = {
    "legistar": "The government’s published votes",
    "clerk_record": "The clerk’s meeting record",
}
# When the privacy step gives nothing back, the title it was given is never served instead.
TITLE_NOT_SHOWN = "A recorded vote (title not shown)"
_SLUG_RE = re.compile(r"^[a-z0-9-]{1,80}$")


class OfficialVoteMember(BaseModel):
    name: str = Field(description="The official's name as the record prints it.")
    vote: Vote


class OfficialVoteTopic(BaseModel):
    query_id: str
    title: str


class OfficialVoteTopicCount(OfficialVoteTopic):
    votes: int = Field(description="Recorded votes on this topic here.")
    split: int = Field(description="Of those, how many had members on both sides.")


class OfficialVoteItem(BaseModel):
    id: str
    title: str
    result: Literal["passed", "failed"] | None = None
    action: str | None = Field(
        None,
        description="The action as recorded, which says what a Yes was a vote for.",
    )
    meeting_date: str
    body_name: str | None = None
    yes: int | None = Field(
        None,
        description="Members named as voting yes; null when the record names no one.",
    )
    no: int | None = Field(
        None,
        description="Members named as voting no; null when the record names no one.",
    )
    is_split: bool = False
    names_known: bool
    members: list[OfficialVoteMember] = Field(default_factory=list)
    topics: list[OfficialVoteTopic] = Field(default_factory=list)
    meeting_href: str | None = Field(
        None,
        description="Our page for the meeting, when one recording of it is certain.",
    )
    source_label: str
    source_url: str | None = None


class OfficialVotesResponse(BaseModel):
    jurisdiction_id: str
    topic: str | None = None
    topics: list[OfficialVoteTopicCount] = Field(default_factory=list)
    items: list[OfficialVoteItem] = Field(default_factory=list)
    total: int = Field(
        0,
        description="Recorded votes on our topics here (on the picked topic, when one is picked).",
    )
    split_total: int = Field(
        0, description="Of those, how many had members on both sides."
    )


TOPICS_SQL = """
    SELECT t.query_id, t.name AS title, count(*)::int AS votes, (count(*) FILTER (WHERE i.is_split))::int AS split
    FROM meeting_roll_call_item AS i
    JOIN meeting_roll_call_topic AS x USING (roll_call_item_id)
    JOIN civicsearch_topic AS t ON t.topic_id = x.topic_id
    WHERE i.jurisdiction_id = $1::text
    GROUP BY 1, 2
"""

# $1 jurisdiction_id, $2 topic slug or null, $3 limit. Split votes first, then newest.
ITEMS_SQL = """
    WITH here AS (
        SELECT i.*
        FROM meeting_roll_call_item AS i
        WHERE i.jurisdiction_id = $1::text
          AND EXISTS (
              SELECT 1
              FROM meeting_roll_call_topic AS x
              JOIN civicsearch_topic AS t ON t.topic_id = x.topic_id
              WHERE x.roll_call_item_id = i.roll_call_item_id
                AND ($2::text IS NULL OR t.query_id = $2::text)
          )
    ),
    page AS (
        SELECT
            here.*,
            count(*) OVER ()::int AS total,
            (count(*) FILTER (WHERE is_split) OVER ())::int AS split_total
        FROM here
        ORDER BY is_split DESC, meeting_date DESC, roll_call_item_id
        LIMIT $3
    )
    SELECT
        p.*,
        (
            SELECT json_agg(json_build_object('name', v.official_name, 'vote', v.vote) ORDER BY v.position, v.official_name)
            FROM meeting_roll_call AS v
            WHERE v.roll_call_item_id = p.roll_call_item_id
        ) AS members,
        (
            SELECT json_agg(json_build_object('query_id', t.query_id, 'title', t.name) ORDER BY t.name)
            FROM meeting_roll_call_topic AS x
            JOIN civicsearch_topic AS t ON t.topic_id = x.topic_id
            WHERE x.roll_call_item_id = p.roll_call_item_id
        ) AS topics
    FROM page AS p
    ORDER BY p.is_split DESC, p.meeting_date DESC, p.roll_call_item_id
"""


def _list(value: Any) -> list[dict[str, Any]]:
    """asyncpg hands json back as text."""
    return (json.loads(value) if isinstance(value, str) else value) or []


def _topics_in_order(rows: list[dict[str, Any]]) -> list[OfficialVoteTopicCount]:
    """The topics with pages of their own first, then the rest; within each, the most votes first."""
    active = topic_registry.ACTIVE_CURATED or frozenset()
    rows = sorted(
        rows, key=lambda r: (r["query_id"] not in active, -r["votes"], r["title"])
    )
    return [OfficialVoteTopicCount(**r) for r in rows]


def _item(r: dict[str, Any], officials: OfficialsSnapshot) -> OfficialVoteItem:
    title = (
        redact_text(
            r["item_title"],
            r["state_code"],
            r["jurisdiction_name"],
            _officials=officials,
        )
        or TITLE_NOT_SHOWN
    )
    named = bool(r["names_known"])
    return OfficialVoteItem(
        id=r["roll_call_item_id"],
        title=title,
        result=r["result"],
        action=r["action"],
        meeting_date=r["meeting_date"].isoformat(),
        body_name=r["body_name"],
        yes=r["yes_count"] if named else None,
        no=r["no_count"] if named else None,
        is_split=bool(r["is_split"]),
        names_known=named,
        members=_list(r["members"]) if named else [],
        topics=_list(r["topics"]),
        meeting_href=_internal_meeting_url(r["video_id"]) or None,
        source_label=SOURCE_LABELS.get(r["source"], "The government’s record"),
        source_url=r["source_url"]
        if str(r["source_url"] or "").startswith(("https://", "http://"))
        else None,
    )


@router.get(
    "/places/{jurisdiction_id}/official-votes", response_model=OfficialVotesResponse
)
async def get_official_votes(
    jurisdiction_id: str = Path(..., min_length=1, max_length=128),
    topic: str | None = Query(
        None,
        max_length=80,
        description="One of our topics, by its slug. Every topic when left out.",
    ),
    limit: int = Query(10, ge=1, le=100),
) -> OfficialVotesResponse:
    """Recorded votes on our topics, with each official's own vote where the record names them (#5632)."""
    pid = clean_place_id(jurisdiction_id)
    if not pid:
        raise HTTPException(status_code=400, detail="Invalid jurisdiction_id")
    if topic is not None and not _SLUG_RE.match(topic):
        raise HTTPException(status_code=400, detail="Invalid topic")

    with tracer.start_as_current_span("official_votes.list") as span:
        span.set_attribute("place.jurisdiction_id", pid)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                topics = [dict(r) for r in await conn.fetch(TOPICS_SQL, pid)]
                rows = (
                    [dict(r) for r in await conn.fetch(ITEMS_SQL, pid, topic, limit)]
                    if topics
                    else []
                )
        except asyncpg.UndefinedTableError:
            logger.warning(
                "meeting_roll_call_item not published yet; no votes by name for {}", pid
            )
            return OfficialVotesResponse(jurisdiction_id=pid, topic=topic)
        except Exception as exc:
            logger.error(
                "official votes query failed for {}: {}", pid, type(exc).__name__
            )
            raise HTTPException(
                status_code=500, detail="Failed to load recorded votes."
            ) from exc

    answer = OfficialVotesResponse(
        jurisdiction_id=pid, topic=topic, topics=_topics_in_order(topics)
    )
    if not rows:
        return answer
    await ensure_officials()
    officials = current_officials_snapshot()
    answer.items = await asyncio.to_thread(lambda: [_item(r, officials) for r in rows])
    answer.total, answer.split_total = rows[0]["total"], rows[0]["split_total"]
    return answer
