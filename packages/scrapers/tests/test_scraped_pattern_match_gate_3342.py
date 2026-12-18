"""Regression tests for #3342: stored scraped pattern_match candidates pass the gate & state-parameterized handles."""

from __future__ import annotations

import asyncio
from typing import Any, Self

import pytest
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def test_scraped_pattern_match_home_title_without_backlink_is_rejected() -> None:
    """#3342: a scraped pattern_match candidate with title 'Home' and no backlink is rejected."""
    rejected: list[dict[str, Any]] = []
    chosen = mod.choose_scraped_channel(
        [
            {
                "channel_id": "UC_BAD_1",
                "channel_url": "https://www.youtube.com/@CityOfCincinnati",
                "channel_title": "Home",
                "discovery_method": "pattern_match",
                "confidence": 0.9,
                "video_count": 1,
            }
        ],
        jurisdiction_name="Cincinnati",
        jurisdiction_type="municipality",
        state_code="AR",
        website_url="https://cincinnatiar.gov",
        rejected_out=rejected,
    )
    assert chosen == {}
    assert len(rejected) == 1
    assert rejected[0]["outcome"] == "rejected_pattern_gate"
    assert rejected[0]["channel_url"] == "https://www.youtube.com/@CityOfCincinnati"


def test_scraped_page_tab_title_requires_gate_even_for_website_scrape() -> None:
    """#3342: a candidate whose title is only a YouTube page tab ('Videos', 'Playlists', etc.) must pass the gate."""
    rejected: list[dict[str, Any]] = []
    chosen = mod.choose_scraped_channel(
        [
            {
                "channel_id": "UC_TAB_1",
                "channel_url": "https://www.youtube.com/@SunsetCity",
                "channel_title": "Playlists",
                "discovery_method": "website_scrape",
                "confidence": 0.95,
                "video_count": 1,
            }
        ],
        jurisdiction_name="Sunset",
        jurisdiction_type="municipality",
        state_code="AR",
        website_url="",
        rejected_out=rejected,
    )
    assert chosen == {}
    assert len(rejected) == 1
    assert rejected[0]["outcome"] == "rejected_pattern_gate"


def test_scraped_pattern_match_passes_with_backlink_state_and_meeting_signal() -> None:
    """A pattern_match candidate with backlink, state, meeting signal, and matching name is accepted."""
    rejected: list[dict[str, Any]] = []
    chosen = mod.choose_scraped_channel(
        [
            {
                "channel_id": "UC_GOOD_1",
                "channel_url": "https://www.youtube.com/@CityOfBentonAR",
                "channel_title": "City of Benton, AR City Council",
                "channel_description": "Official City Council meetings for Benton, Arkansas. https://bentonar.org",
                "external_links": ["https://bentonar.org"],
                "discovery_method": "pattern_match",
                "confidence": 0.6,
                "video_count": 42,
            }
        ],
        jurisdiction_name="Benton",
        jurisdiction_type="municipality",
        state_code="AR",
        website_url="https://bentonar.org",
        rejected_out=rejected,
    )
    assert chosen["channel_id"] == "UC_GOOD_1"
    assert rejected == []


def test_scraped_pattern_match_rejects_other_government_even_with_backlink() -> None:
    """A candidate that names another government is rejected with outcome=rejected_other_government."""
    rejected: list[dict[str, Any]] = []
    chosen = mod.choose_scraped_channel(
        [
            {
                "channel_id": "UC_OTHER_1",
                "channel_url": "https://www.youtube.com/@WashingtonCountyAR",
                "channel_title": "Washington County, AR County Commission Meetings",
                "channel_description": "Includes Cincinnati, AR notices. https://cincinnatiar.gov",
                "external_links": ["https://cincinnatiar.gov"],
                "back_links_to_jurisdiction_website": True,
                "discovery_method": "pattern_match",
                "confidence": 0.6,
                "video_count": 10,
            }
        ],
        jurisdiction_name="Cincinnati",
        jurisdiction_type="municipality",
        state_code="AR",
        website_url="https://cincinnatiar.gov",
        rejected_out=rejected,
    )
    assert chosen == {}
    assert len(rejected) == 1
    assert rejected[0]["outcome"] == "rejected_other_government"


def test_discover_channels_records_rejected_scraped_pattern_match_and_falls_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """discover_channels records rejected scraped pattern_match probes and does not load them."""
    probes: list[dict[str, Any]] = []
    fallback_called = False

    class FakeDiscovery:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def _record_channel_probe(self, probe: dict[str, Any]) -> None:
            probes.append(probe)

        async def discover_channels(self, **_kw: Any) -> list[dict[str, Any]]:
            nonlocal fallback_called
            fallback_called = True
            return []

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    rows = [
        {
            "jurisdiction_id": "rye_0500001",
            "geoid": "0500001",
            "county_name": "Rye",
            "entity": "municipalities",
            "jurisdiction_type": "municipality",
            "website_url": "https://ryear.gov",
            "scraped_youtube_channels": [
                {
                    "channel_id": "UC_RYE_AL",
                    "channel_url": "https://www.youtube.com/@RyeAL",
                    "channel_title": "Home",
                    "discovery_method": "pattern_match",
                    "video_count": 1,
                }
            ],
        }
    ]
    out = asyncio.run(mod.discover_channels(rows, "AR"))
    assert fallback_called is True
    assert out[0]["channel_id"] == ""
    assert out[0]["channel_url"] == ""
    assert len(probes) == 1
    assert probes[0]["outcome"] == "rejected_pattern_gate"


def test_handle_patterns_use_jurisdiction_state_not_alabama() -> None:
    """#3342: handle patterns use the jurisdiction's own state code and state name, never hardcoded AL/Alabama."""
    d = object.__new__(YouTubeChannelDiscovery)
    ar_city = d._generate_handle_patterns("Rye", "AR", None, include_city_patterns=True)
    assert "RyeAR" in ar_city
    assert "RyeArkansas" in ar_city
    # #4586: the templates that never found a kept channel are retired.
    assert "RyeCityAR" not in ar_city and "RyeCityArkansas" not in ar_city
    assert all("AL" not in h and "Alabama" not in h for h in ar_city)

    ar_county = d._generate_handle_patterns("", "AR", "Saline County", include_city_patterns=False)
    assert "SalineCountyAR" in ar_county
    assert "SalineCoAR" not in ar_county
    assert all("AL" not in h for h in ar_county)

    nc_city = d._generate_handle_patterns("Cary", "NC", None, include_city_patterns=True)
    assert "CaryNC" in nc_city
    assert "CaryNorthCarolina" in nc_city
    assert "CaryCityNorthCarolina" not in nc_city
