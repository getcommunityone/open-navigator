"""Warm the topic places cache after a restart (#2539).

The places answer (``GET /api/topics/{id}/places``) is cached in process for ``TOPIC_PLACES_CACHE_TTL_S``, so only the
first call per (topic, state, side) after a restart pays the cold reads; under load those first calls took 3.7-22 s.
This module fills the cache in the background once the API is up, so a reader's drilled map is served warm.

Off unless ``TOPIC_PLACES_PREWARM`` lists topic ids (``"12,40"``): a warm-up reads the warehouse, and a boot must not wake
the database unless the operator asks for it (#3539). ``TOPIC_PLACES_PREWARM_SIDES`` picks the sides (default
``public,council``), and ``TOPIC_PLACES_PREWARM_CONCURRENCY`` how many reads run at once (default 2, so the warm-up never
crowds out readers). A failed state is logged and skipped; nothing is cached for it, so the reader's call reads live.
"""

from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional

from loguru import logger

# The 50 states and DC: the states a drilled map can open.
STATE_CODES: tuple[str, ...] = (
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA",
    "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR",
    "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
)
DEFAULT_SIDES: tuple[str, ...] = ("public", "council")


@dataclass
class PrewarmPlan:
    topic_ids: list[int]
    sides: list[str]
    states: list[str] = field(default_factory=lambda: list(STATE_CODES))
    concurrency: int = 2

    def keys(self) -> list[tuple[int, str, str]]:
        return [(t, s, side) for t in self.topic_ids for side in self.sides for s in self.states]


@dataclass
class PrewarmResult:
    warmed: int = 0
    failed: list[tuple[int, str, str]] = field(default_factory=list)
    seconds: float = 0.0


def _ints(raw: str) -> list[int]:
    out: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(part))
        except ValueError:
            logger.warning("TOPIC_PLACES_PREWARM: ignoring non-numeric topic id {!r}", part)
    return out


def plan_from_env(env: Optional[dict[str, str]] = None) -> Optional[PrewarmPlan]:
    """The warm-up the environment asks for, or None when it is off (no topic ids)."""
    env = dict(os.environ) if env is None else env
    topic_ids = _ints(env.get("TOPIC_PLACES_PREWARM", ""))
    if not topic_ids:
        return None
    valid = {"public", "council", "all"}
    sides = [s.strip().lower() for s in env.get("TOPIC_PLACES_PREWARM_SIDES", ",".join(DEFAULT_SIDES)).split(",")]
    sides = [s for s in sides if s in valid] or list(DEFAULT_SIDES)
    try:
        concurrency = max(1, int(env.get("TOPIC_PLACES_PREWARM_CONCURRENCY", "2")))
    except ValueError:
        concurrency = 2
    return PrewarmPlan(topic_ids=topic_ids, sides=sides, concurrency=concurrency)


async def run_prewarm(
    plan: PrewarmPlan, fetch: Callable[[int, str, str], Awaitable[object]]
) -> PrewarmResult:
    """Call ``fetch(topic_id, state, side)`` for every key, ``plan.concurrency`` at a time. The fetch is the route
    itself, so a real answer lands in its cache; an error is logged and the key skipped."""
    result = PrewarmResult()
    sem = asyncio.Semaphore(plan.concurrency)
    started = time.monotonic()

    async def one(key: tuple[int, str, str]) -> None:
        async with sem:
            try:
                await fetch(*key)
                result.warmed += 1
            except Exception as exc:  # noqa: BLE001 - a warm-up never fails the API
                result.failed.append(key)
                logger.warning("topic places warm-up skipped topic={} state={} side={}: {}", *key, exc)

    await asyncio.gather(*(one(k) for k in plan.keys()))
    result.seconds = time.monotonic() - started
    logger.success(
        "topic places warm-up: {} warmed, {} skipped in {:.1f}s", result.warmed, len(result.failed), result.seconds
    )
    return result


async def _route_fetch(topic_id: int, state: str, side: str) -> object:
    from api.routes import topics

    return await topics.topic_places(topic_id=topic_id, state=state, side=topics.TopicSide(side), proposition=None)


def schedule_prewarm(env: Optional[dict[str, str]] = None) -> Optional[asyncio.Task]:
    """Start the warm-up in the background when the environment asks for it; never blocks startup."""
    plan = plan_from_env(env)
    if plan is None:
        logger.info("topic places warm-up off (set TOPIC_PLACES_PREWARM to topic ids to turn it on)")
        return None
    logger.info(
        "topic places warm-up: topics {} x {} states x sides {}", plan.topic_ids, len(plan.states), plan.sides
    )
    return asyncio.get_running_loop().create_task(run_prewarm(plan, _route_fetch))
