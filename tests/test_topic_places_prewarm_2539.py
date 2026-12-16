"""#2539: the topic places warm-up fills the route's own cache after a restart, and stays off unless asked for."""

from __future__ import annotations

import asyncio

import pytest

from api.routes import topic_places_prewarm as pw
from api.routes import topics


def test_off_without_topic_ids():
    assert pw.plan_from_env({}) is None
    assert pw.plan_from_env({"TOPIC_PLACES_PREWARM": " , x "}) is None


def test_plan_reads_topics_sides_and_concurrency():
    plan = pw.plan_from_env(
        {"TOPIC_PLACES_PREWARM": "12, 40", "TOPIC_PLACES_PREWARM_SIDES": "public,bogus", "TOPIC_PLACES_PREWARM_CONCURRENCY": "4"}
    )
    assert plan.topic_ids == [12, 40]
    assert plan.sides == ["public"]
    assert plan.concurrency == 4
    assert len(plan.states) == 51 and "DC" in plan.states
    assert len(plan.keys()) == 2 * 1 * 51


def test_plan_defaults_to_both_sides():
    plan = pw.plan_from_env({"TOPIC_PLACES_PREWARM": "7"})
    assert plan.sides == ["public", "council"]
    assert plan.concurrency == 2


def test_run_calls_every_key_within_concurrency_and_skips_failures():
    plan = pw.PrewarmPlan(topic_ids=[1], sides=["public"], states=["AL", "IN", "MS"], concurrency=2)
    seen, live, peak = [], 0, 0

    async def fetch(t, s, side):
        nonlocal live, peak
        live += 1
        peak = max(peak, live)
        await asyncio.sleep(0.01)
        live -= 1
        if s == "IN":
            raise RuntimeError("cold read timed out")
        seen.append((t, s, side))

    result = asyncio.run(pw.run_prewarm(plan, fetch))
    assert sorted(seen) == [(1, "AL", "public"), (1, "MS", "public")]
    assert result.warmed == 2
    assert result.failed == [(1, "IN", "public")]
    assert peak <= 2


def test_route_fetch_lands_in_the_route_cache(monkeypatch):
    """The warm-up calls the route itself, so the reader's first call is a cache hit."""
    calls = []

    async def fake_route(*, topic_id, state, side, proposition):
        calls.append((topic_id, state, side, proposition))
        return "answer"

    monkeypatch.setattr(topics, "topic_places", fake_route)
    out = asyncio.run(pw._route_fetch(5, "IN", "council"))
    assert out == "answer"
    assert calls == [(5, "IN", topics.TopicSide.council, None)]


def test_schedule_is_a_noop_when_off():
    async def go():
        return pw.schedule_prewarm({})

    assert asyncio.run(go()) is None


def test_schedule_starts_a_background_task(monkeypatch):
    seen = []

    async def fake_fetch(t, s, side):
        seen.append((t, s, side))

    monkeypatch.setattr(pw, "_route_fetch", fake_fetch)

    async def go():
        task = pw.schedule_prewarm({"TOPIC_PLACES_PREWARM": "3", "TOPIC_PLACES_PREWARM_SIDES": "public"})
        assert task is not None
        return await task

    result = asyncio.run(go())
    assert result.warmed == 51
    assert len(seen) == 51


@pytest.mark.parametrize("side", ["public", "council", "all"])
def test_every_side_is_a_route_side(side):
    assert topics.TopicSide(side).value == side
