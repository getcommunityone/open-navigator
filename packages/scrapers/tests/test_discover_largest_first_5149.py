"""#5149: the biggest places in every state first, and every website in a band before its YouTube searches."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any, Self

import pytest
from scrapers.youtube import load_missing_county_channels as mod


def test_bands_stop_at_the_floor() -> None:
    assert mod.population_bands(10_000) == [(100_000, None), (50_000, 100_000), (25_000, 50_000), (10_000, 25_000)]
    assert mod.population_bands(0)[-1] == (0, 10_000)
    assert mod.population_bands(60_000) == [(100_000, None), (60_000, 100_000)]


def test_a_band_reads_every_states_websites_then_searches_then_moves_down() -> None:
    passes = mod.largest_first_passes(["AL", "WY"], mod.DEFAULT_ENTITIES, min_population=50_000)
    assert [(p.band[0], p.sites_only, p.state_code) for p in passes if p.band] == [
        (100_000, True, "AL"), (100_000, True, "WY"), (100_000, False, "AL"), (100_000, False, "WY"),
        (50_000, True, "AL"), (50_000, True, "WY"), (50_000, False, "AL"), (50_000, False, "WY"),
    ]
    # Districts have no population, so a floor leaves them out.
    assert all(p.entities == ("counties", "cities", "townships") for p in passes)


def test_no_floor_keeps_the_district_passes_last() -> None:
    passes = mod.largest_first_passes(["AL"], mod.DEFAULT_ENTITIES)
    assert [p.entities for p in passes[-2:]] == [("school_districts",), ("special_districts",)]


def test_band_is_only_in_the_sql_when_asked_for() -> None:
    plain = mod.missing_jurisdictions_sql(entity="cities", with_cohort=False, recheck_after_days=60)
    banded = mod.missing_jurisdictions_sql(
        entity="cities", with_cohort=False, recheck_after_days=60, population_band=True
    )
    assert "%(min_pop)s" not in plain
    assert "COALESCE(p.population, 0) >= %(min_pop)s" in banded
    # One pass over the websites, not one scan per place.
    assert "LATERAL" not in plain and "DISTINCT ON (iw.jurisdiction_id)" in plain


def _place(name: str, website: str = "https://alpha.gov", checked: datetime | None = None) -> dict[str, Any]:
    return {
        "jurisdiction_id": f"{name.lower()}_1", "geoid": name[:2], "county_name": name, "entity": "cities",
        "jurisdiction_type": "city", "website_url": website, "scraped_youtube_channels": [], "site_checked_at": checked,
    }


def test_the_website_phase_leaves_out_places_that_need_only_the_search() -> None:
    assert mod.needs_site_read(_place("Alpha"), 60)
    assert not mod.needs_site_read(_place("Beta", website=""), 60)
    assert not mod.needs_site_read(_place("Gamma", checked=datetime.now(UTC)), 60)


@pytest.mark.parametrize("sites_only", [True, False])
def test_the_website_phase_spends_no_search_and_keeps_the_place_queued(
    monkeypatch: pytest.MonkeyPatch, sites_only: bool
) -> None:
    calls: list[dict[str, Any]] = []

    class FakeDiscovery:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_a: object) -> None:
            return None

        async def discover_channels(self, **kw: Any) -> list[dict[str, Any]]:
            calls.append(kw)
            return []

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    sites: list[str] = []
    searched: list[str] = []
    asyncio.run(
        mod.discover_channels(
            [_place("Alpha")], "AL", recheck_after_days=60, site_pool_size=0, sites_only=sites_only,
            on_checked=lambda r: searched.append(r["county_name"]),
            on_site_checked=lambda r: sites.append(r["county_name"]),
        )
    )
    assert calls[0].get("skip_search", False) is sites_only
    assert sites == ["Alpha"]
    assert searched == ([] if sites_only else ["Alpha"])


def test_skip_search_runs_neither_search(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

    async def run(skip: bool) -> list[str]:
        ran: list[str] = []
        d = YouTubeChannelDiscovery(youtube_api_key="k")

        async def api(*_a: Any, **_k: Any) -> list[dict[str, Any]]:
            ran.append("api")
            return []

        async def vidnav(*_a: Any, **_k: Any) -> list[dict[str, Any]]:
            ran.append("vidnav")
            return []

        monkeypatch.setattr(d, "_search_youtube_api", api)
        monkeypatch.setattr(d, "_search_vidnavigator", vidnav)
        monkeypatch.setattr(d, "_vidnav_can_search", lambda: True)
        # No website and no guessed handles: nothing here may reach YouTube.
        await d.discover_channels(
            city_name="Alpha", state_code="AL", skip_handle_patterns=True, skip_search=skip
        )
        await d.client.aclose()
        return ran

    assert asyncio.run(run(True)) == []
    assert asyncio.run(run(False)) == ["api", "vidnav"]
