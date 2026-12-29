"""Tests for free website-only tail passes under --order largest-first --min-population > 0 (#5455)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from scrapers.youtube import load_missing_county_channels as mod

LA = ZoneInfo("America/Los_Angeles")


def test_tail_sites_only_appends_under_floor_and_districts_as_sites_only() -> None:
    passes = mod.largest_first_passes(
        ["AL", "WY"],
        mod.DEFAULT_ENTITIES,
        min_population=50_000,
        tail_sites_only=True,
    )
    main_passes = [p for p in passes if not p.tail]
    tail_passes = [p for p in passes if p.tail]

    # Floored bands run first identically (sites then search for each band across every state).
    assert [(p.band[0], p.sites_only, p.state_code) for p in main_passes if p.band] == [
        (100_000, True, "AL"),
        (100_000, True, "WY"),
        (100_000, False, "AL"),
        (100_000, False, "WY"),
        (50_000, True, "AL"),
        (50_000, True, "WY"),
        (50_000, False, "AL"),
        (50_000, False, "WY"),
    ]
    assert all(p.entities == ("counties", "cities", "townships") for p in main_passes)

    # Tail passes are strictly sites_only=True (zero YouTube API search quota) in priority order:
    # 1) under-floor counties/cities/townships, 2) school_districts, 3) special_districts.
    assert all(p.sites_only for p in tail_passes)
    assert [(p.band, p.entities, p.state_code) for p in tail_passes] == [
        ((0, 50_000), ("counties", "cities", "townships"), "AL"),
        ((0, 50_000), ("counties", "cities", "townships"), "WY"),
        (None, ("school_districts",), "AL"),
        (None, ("school_districts",), "WY"),
        (None, ("special_districts",), "AL"),
        (None, ("special_districts",), "WY"),
    ]


def test_tail_sites_only_respects_requested_entities() -> None:
    passes = mod.largest_first_passes(
        ["AL"],
        ("cities", "school_districts"),
        min_population=10_000,
        tail_sites_only=True,
    )
    tail_passes = [p for p in passes if p.tail]
    assert [(p.band, p.entities, p.sites_only) for p in tail_passes] == [
        ((0, 10_000), ("cities",), True),
        (None, ("school_districts",), True),
    ]


def test_tail_sites_only_disabled_when_min_population_is_zero() -> None:
    passes = mod.largest_first_passes(
        ["AL"],
        mod.DEFAULT_ENTITIES,
        min_population=0,
        tail_sites_only=True,
    )
    assert not any(p.tail for p in passes)
    assert [p.entities for p in passes[-2:]] == [("school_districts",), ("special_districts",)]


def test_tail_cutoff_reached_before_midnight_pacific() -> None:
    start_day = date(2026, 12, 27)
    assert not mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 27, 0, 5, tzinfo=LA))
    assert not mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 27, 14, 30, tzinfo=LA))
    assert not mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 27, 23, 49, tzinfo=LA))
    # 10 minutes before midnight Pacific -> stops cleanly so discover-watch starts fresh at 2:05 AM CT.
    assert mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 27, 23, 50, tzinfo=LA))
    assert mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 27, 23, 59, tzinfo=LA))
    # Next Pacific calendar day (passed midnight) -> also stops cleanly.
    assert mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 28, 0, 1, tzinfo=LA))
    # Works with UTC timestamps too (2026-12-28 07:50 UTC == 2026-12-27 23:50 PST).
    assert mod.tail_cutoff_reached(start_day, now=datetime(2026, 12, 28, 7, 50, tzinfo=UTC))
