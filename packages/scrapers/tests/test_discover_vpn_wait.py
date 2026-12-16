"""#700: Discover waits for VPN recovery on VpnRequiredError and retries the same county."""

from __future__ import annotations

import asyncio

from scrapers.youtube import load_missing_county_channels as lmc
from scrapers.youtube.vpn_guard import VpnRequiredError


def test_discover_channels_waits_and_retries_same_county_on_vpn_drop(monkeypatch):
    attempts: list[str] = []
    waited: list[str] = []

    class FakeDiscovery:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def discover_channels(self, **kw):
            county = kw["county_name"]
            attempts.append(county)
            if county == "Coffee County" and attempts.count("Coffee County") == 1:
                raise VpnRequiredError("Surfshark is off: connect it, then re-run")
            return [
                {
                    "channel_id": f"UC_{county[:4]}",
                    "channel_url": f"https://www.youtube.com/channel/UC_{county[:4]}",
                    "channel_title": f"{county}, AL",
                    "discovery_method": "youtube_api",
                }
            ]

    monkeypatch.setattr(lmc, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(lmc, "wait_until_vpn_up", lambda what: waited.append(what))

    rows = [
        {"jurisdiction_id": "coffee_01031", "geoid": "01031", "county_name": "Coffee County"},
        {"jurisdiction_id": "mobile_01097", "geoid": "01097", "county_name": "Mobile County"},
    ]
    checked: list[str] = []
    out = asyncio.run(
        lmc.discover_channels(
            rows,
            "AL",
            skip_homepage_scrape=True,
            on_checked=lambda r: checked.append(r["geoid"]),
        )
    )

    assert attempts == ["Coffee County", "Coffee County", "Mobile County"]
    assert waited == ["discover Coffee County, AL"]
    assert checked == ["01031", "01097"]
    assert [r["channel_id"] for r in out] == ["UC_Coff", "UC_Mobi"]


def test_discover_channels_waits_and_retries_scraped_channel_resolution(monkeypatch):
    resolve_attempts = {"n": 0}
    waited: list[str] = []

    class FakeDiscovery:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def _check_channel_exists(self, url: str, method: str):
            resolve_attempts["n"] += 1
            if resolve_attempts["n"] == 1:
                raise VpnRequiredError("Surfshark is off: connect it, then re-run")
            return {
                "channel_id": "UC_RESOLVED",
                "channel_url": url,
                "channel_title": "Baldwin County",
                "discovery_method": method,
            }

    monkeypatch.setattr(lmc, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(lmc, "wait_until_vpn_up", lambda what: waited.append(what))

    rows = [
        {
            "jurisdiction_id": "baldwin_01003",
            "geoid": "01003",
            "county_name": "Baldwin County",
            "scraped_youtube_channels": [
                {
                    "channel_url": "https://www.youtube.com/@BaldwinCountyAL",
                    "discovery_method": "website_scrape",
                }
            ],
        }
    ]
    out = asyncio.run(lmc.discover_channels(rows, "AL", skip_homepage_scrape=True))

    assert resolve_attempts["n"] == 2
    assert waited == ["discover Baldwin County, AL"]
    assert out[0]["channel_id"] == "UC_RESOLVED"
