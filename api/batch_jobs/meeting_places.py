"""Counts and cost of the meeting-places job (#5463), for the batch jobs page. Read from the warehouse."""

from __future__ import annotations

from typing import Any

from llm.mentions.referenced.prompt import PROMPT_VERSION
from llm.mentions.referenced.run import MODEL
from llm.usage.prices import load_prices, model_price
from pydantic import BaseModel

_ANSWERS_SQL = """
SELECT count(DISTINCT meeting_id) AS meetings_read,
       count(DISTINCT meeting_id) FILTER (WHERE answered_at > now() - interval '24 hours') AS meetings_read_24h,
       coalesce(sum(input_tokens), 0) AS input_tokens,
       coalesce(sum(output_tokens), 0) AS output_tokens,
       coalesce(sum(input_tokens) FILTER (WHERE answered_at > now() - interval '24 hours'), 0) AS input_tokens_24h,
       coalesce(sum(output_tokens) FILTER (WHERE answered_at > now() - interval '24 hours'), 0) AS output_tokens_24h
FROM bronze.bronze_meeting_reference_answer
WHERE prompt_version = $1 AND status = 'ok'
"""
_PLACES_SQL = """
SELECT count(*) AS places, count(tract_geoid) AS places_with_tract,
       count(*) FILTER (WHERE is_private_home) AS private_homes
FROM gold.meeting_place_tract
"""
_WAITING_SQL = "SELECT count(*) AS n FROM bronze.bronze_meeting_reference_batch WHERE collected_at IS NULL"


class MeetingPlacesStatus(BaseModel):
    meetings_read: int
    meetings_read_24h: int
    places: int
    places_with_tract: int
    private_homes: int
    cost_usd: float | None
    cost_24h_usd: float | None
    batches_waiting: int


def cost(input_tokens: int, output_tokens: int, rates: dict[str, float] | None) -> float | None:
    if not rates:
        return None
    return round((input_tokens * rates["input_usd_per_1m"] + output_tokens * rates["output_usd_per_1m"]) / 1e6, 4)


async def read_status(conn: Any) -> MeetingPlacesStatus:
    a = await conn.fetchrow(_ANSWERS_SQL, PROMPT_VERSION)
    p = await conn.fetchrow(_PLACES_SQL)
    waiting = await conn.fetchrow(_WAITING_SQL)
    rates = model_price(MODEL, "batch", load_prices())
    return MeetingPlacesStatus(
        meetings_read=a["meetings_read"],
        meetings_read_24h=a["meetings_read_24h"],
        cost_usd=cost(a["input_tokens"], a["output_tokens"], rates),
        cost_24h_usd=cost(a["input_tokens_24h"], a["output_tokens_24h"], rates),
        batches_waiting=waiting["n"],
        **dict(p),
    )
