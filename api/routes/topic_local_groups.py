"""
Local groups on a topic (#2235): the independent groups organizing against Flock cameras, listed by DeFlock.

``GET /api/topics/{topic}/local-groups?state=&city=``
    Groups from ``public.alpr_local_group``, loaded from a saved copy of https://deflock.org/groups. They exist only
    for the ``license-plate-readers`` topic; any other topic answers 200 with ``available: false`` and no groups.
    No ``state``: every group (US first, then elsewhere), ``scope`` ``national``. A ``state``: that state's groups,
    ``scope`` ``state``. ``state`` plus ``city``: the groups tied to that city (their jurisdiction is the city, or the
    listed area names it), ``scope`` ``city``; when none, the state's groups with ``scope`` ``state``, so the
    client can say which place the list is for.

The groups are independently run and are not affiliated with DeFlock; the response says so in ``note`` and credits
DeFlock in ``source_name`` / ``source_url``. A relation that is not published yet answers 200 with
``available: false``.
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

#: The one topic these groups belong to.
GROUPS_TOPIC = "license-plate-readers"
SOURCE_NAME = "DeFlock"
SOURCE_URL = "https://deflock.org/groups"
NOTE = "These groups are independently run and are not affiliated with DeFlock."


class LocalGroup(BaseModel):
    group_id: str
    name: str
    area: str | None = None
    state_code: str | None = None
    state: str | None = None
    country: str | None = None
    website_url: str | None = None
    link_kind: str | None = None
    description: str | None = None


class TopicLocalGroups(BaseModel):
    topic_slug: str
    available: bool = False
    scope: str = "national"
    state_code: str | None = None
    state: str | None = None
    city: str | None = None
    total: int = 0
    groups: list[LocalGroup] = []
    source_name: str = SOURCE_NAME
    source_url: str = SOURCE_URL
    note: str = NOTE
    last_updated: str | None = None


# $1 state_code (or null), $2 city (or null). city_match: the group's jurisdiction is a city or town of that name
# in that state ("Birmingham" or "Birmingham city"), or the city is one of the places its area lists, compared as
# whole names ("Wilmington & New Hanover Counties" lists "wilmington"), so "Eden" never matches "Hidden". No LIKE
# pattern is built from the input, so % and _ in a city name are plain text. US groups first, then by place.
_GROUPS_SQL = r"""
    SELECT g.group_id, g.name, g.area, g.state_code, g.state, g.country, g.website_url, g.link_kind, g.description,
           g.fetched_at,
           ($2::text IS NOT NULL AND (
                (j.jurisdiction_type IN ('city', 'town')
                 AND (lower(j.name) = lower($2::text)
                      OR left(lower(j.name), length($2::text) + 1) = lower($2::text) || ' '))
                OR lower(btrim($2::text)) = ANY (
                    regexp_split_to_array(lower(coalesce(g.area, '')), '\s*(,\s*(and\s+)?|;|/|&|\s+and\s+)\s*')
                )
           )) AS city_match
    FROM alpr_local_group g
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = g.jurisdiction_id
    WHERE ($1::text IS NULL OR g.state_code = $1::text)
    ORDER BY (g.country <> 'US'), g.state, g.area NULLS LAST, g.name
"""


def shape_groups(rows: list[dict[str, Any]]) -> list[LocalGroup]:
    out: list[LocalGroup] = []
    for r in rows:
        if not r.get("name"):
            continue  # never list a group we cannot name
        out.append(
            LocalGroup(
                group_id=str(r["group_id"]),
                name=r["name"],
                area=r.get("area"),
                state_code=r.get("state_code"),
                state=_state_name(r.get("state"), r.get("state_code")),
                country=r.get("country"),
                website_url=r.get("website_url"),
                link_kind=r.get("link_kind"),
                description=r.get("description"),
            )
        )
    return out


@router.get("/{topic}/local-groups", response_model=TopicLocalGroups)
async def topic_local_groups(
    topic: str = Path(..., description="Topic slug; groups exist only for license-plate-readers."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, max_length=100, description="Optional city name; needs state."),
) -> TopicLocalGroups:
    key = _topic_key(topic)
    state_code = _state_code(state)
    city_name = (city or "").strip() or None
    if state_code is None:
        city_name = None  # a city means nothing without its state
    with tracer.start_as_current_span("topic-local-groups") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        empty = TopicLocalGroups(
            topic_slug=key,
            scope="national" if state_code is None else "state",
            state_code=state_code,
            state=_state_name(None, state_code),
            city=city_name,
        )
        if key != GROUPS_TOPIC:
            return empty
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = [dict(r) for r in await conn.fetch(_GROUPS_SQL, state_code, city_name)]
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("topic local groups: relation not published yet ({})", e)
            return empty
        except Exception as exc:
            logger.exception("topic local groups failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Local groups are unavailable right now.") from exc

        scope = "national" if state_code is None else "state"
        if city_name is not None:
            in_city = [r for r in rows if r.get("city_match")]
            if in_city:
                rows, scope = in_city, "city"
        groups = shape_groups(rows)
        span.set_attribute("topics.local_groups", len(groups))
        span.set_attribute("topics.scope", scope)
        fetched = [r["fetched_at"] for r in rows if r.get("fetched_at") is not None]
        return empty.model_copy(
            update={
                "available": True,
                "scope": scope,
                "total": len(groups),
                "groups": groups,
                "last_updated": _iso(max(fetched)) if fetched else None,
            }
        )
