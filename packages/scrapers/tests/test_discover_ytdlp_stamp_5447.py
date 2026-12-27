"""#5447: yt-dlp fallback searches stamp channel_checked_at on misses, and county/city stamps upsert missing rows."""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest

from scrapers.youtube import discover_progress as dp
from scrapers.youtube import load_missing_county_channels as lmc
from scrapers.youtube.discover_action_log import DiscoverIssueStats

COUNTIES = "bronze.bronze_jurisdictions_counties_scraped"
MUNIS = "bronze.bronze_jurisdictions_municipalities_scraped"


def _row(geoid: str = "01031", name: str = "Coffee County") -> dict:
    return {
        "jurisdiction_id": f"coffee_{geoid}",
        "geoid": geoid,
        "county_name": name,
        "jurisdiction_type": "county",
        "entity": "counties",
        "website_url": "",
        "scraped_youtube_channels": [],
    }


def test_ytdlp_finished_search_stamps_channel_checked_when_google_quota_skipped(monkeypatch):
    """When Google quota is out and yt-dlp runs and finishes with no match, the place is stamped checked."""

    class FakeDiscovery:
        def __init__(self):
            self.api_calls_skipped = 0
            self.vidnav_searches_finished = 0
            self.ytdlp_searches_finished = 0
            self.key_pool = MagicMock(has_keys=True)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        def searches_spent(self) -> bool:
            return False

        async def discover_channels(self, **_kw):
            self.api_calls_skipped += 1
            self.ytdlp_searches_finished += 1
            return []

    monkeypatch.setattr(lmc, "YouTubeChannelDiscovery", FakeDiscovery)
    checked: list[str] = []
    issues = DiscoverIssueStats()

    asyncio.run(
        lmc.discover_channels(
            [_row()],
            "AL",
            skip_homepage_scrape=True,
            site_pool_size=0,
            on_checked=lambda r: checked.append(r["geoid"]),
            issues=issues,
        )
    )

    assert checked == ["01031"]
    assert issues.action_counts.get("quotaExceeded", 0) == 0


def test_failed_ytdlp_search_leaves_place_unstamped_when_google_quota_skipped(monkeypatch):
    """If Google quota is out and yt-dlp also failed (did not increment ytdlp_searches_finished), stay unstamped."""

    class FakeDiscovery:
        def __init__(self):
            self.api_calls_skipped = 0
            self.vidnav_searches_finished = 0
            self.ytdlp_searches_finished = 0
            self.key_pool = MagicMock(has_keys=True)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        def searches_spent(self) -> bool:
            return False

        async def discover_channels(self, **_kw):
            self.api_calls_skipped += 1
            return []

    monkeypatch.setattr(lmc, "YouTubeChannelDiscovery", FakeDiscovery)
    checked: list[str] = []
    issues = DiscoverIssueStats()

    asyncio.run(
        lmc.discover_channels(
            [_row()],
            "AL",
            skip_homepage_scrape=True,
            site_pool_size=0,
            on_checked=lambda r: checked.append(r["geoid"]),
            issues=issues,
        )
    )

    assert checked == []
    assert issues.action_counts.get("quotaExceeded", 0) == 1


@pytest.mark.parametrize("stamp", [dp.stamp_site_checked, dp.stamp_channel_checked])
@pytest.mark.parametrize(
    ("entity", "table", "geoid"),
    [
        ("counties", COUNTIES, "01031"),
        ("cities", MUNIS, "0177256"),
        ("municipalities", MUNIS, "0177256"),
    ],
)
def test_county_and_municipality_stamps_insert_missing_row_on_geoid(
    monkeypatch, stamp, entity: str, table: str, geoid: str
):
    conn = MagicMock()
    cur = MagicMock()
    cur.rowcount = 0
    conn.cursor.return_value = cur
    monkeypatch.setattr(dp, "ensure_channel_checked_column", lambda _c: None)
    monkeypatch.setattr(dp, "ensure_site_checked_column", lambda _c: None)

    assert stamp(conn, state_code="al", geoid=geoid, entity=entity) is True
    inserts = [c.args[0] for c in cur.execute.call_args_list if "INSERT INTO" in c.args[0]]
    assert len(inserts) == 1
    assert f"INSERT INTO {table}" in inserts[0]
    assert "ON CONFLICT (geoid)" in inserts[0]
    assert "jurisdiction_id" not in inserts[0]
    conn.commit.assert_called_once()
