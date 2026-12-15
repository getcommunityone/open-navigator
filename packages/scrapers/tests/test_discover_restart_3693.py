"""#3693: a restarted Discover run skips websites it already checked and continues."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def _place(name: str, *, site_checked_at: Any, website: str) -> dict[str, Any]:
    return {
        "jurisdiction_id": f"{name.lower()}_1",
        "geoid": name[:2].upper(),
        "county_name": name,
        "entity": "counties",
        "jurisdiction_type": "county",
        "website_url": website,
        "scraped_youtube_channels": [],
        "site_checked_at": site_checked_at,
    }


def test_site_check_is_fresh_only_inside_the_recheck_window() -> None:
    now = datetime(2026, 12, 15, tzinfo=UTC)
    assert mod.site_check_is_fresh(None, 60, now=now) is False
    assert mod.site_check_is_fresh("", 60, now=now) is False
    assert mod.site_check_is_fresh(now - timedelta(days=1), 60, now=now) is True
    assert mod.site_check_is_fresh(now - timedelta(days=60), 60, now=now) is True
    assert mod.site_check_is_fresh(now - timedelta(days=61), 60, now=now) is False
    assert mod.site_check_is_fresh(now - timedelta(days=1), 0, now=now) is False
    assert mod.site_check_is_fresh("2026-12-14T00:00:00Z", 60, now=now) is True
    assert mod.site_check_is_fresh("not-a-date", 60, now=now) is False
    naive = datetime(2026, 12, 14)
    assert mod.site_check_is_fresh(naive, 60, now=now) is True


def test_restart_after_a_spent_search_allowance_continues_with_unchecked_places() -> None:
    """First run records the website and leaves the search open. The restart skips those sites."""
    calls: list[dict[str, Any]] = []

    class FakeDiscovery:
        def __init__(self) -> None:
            self.api_calls_skipped = 0

        async def __aenter__(self) -> FakeDiscovery:
            return self

        async def __aexit__(self, *_a: object) -> None:
            return None

        async def discover_channels(self, **kw: Any) -> list[dict[str, Any]]:
            calls.append(kw)
            self.api_calls_skipped += 1
            return []

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    try:
        first = [_place("Alpha", site_checked_at=None, website="https://alpha.example.gov"),
                 _place("Beta", site_checked_at=None, website="https://beta.example.gov")]
        site_stamped: list[str] = []
        channel_stamped: list[str] = []
        asyncio.run(
            mod.discover_channels(
                first,
                "AL",
                recheck_after_days=60,
                on_checked=lambda row: channel_stamped.append(row["county_name"]),
                on_site_checked=lambda row: site_stamped.append(row["county_name"]),
            )
        )
        assert [call["skip_website_scrape"] for call in calls] == [False, False]
        assert [call["homepage_url"] for call in calls] == [
            "https://alpha.example.gov",
            "https://beta.example.gov",
        ]
        assert site_stamped == ["Alpha", "Beta"]
        assert channel_stamped == []

        checked_at = datetime.now(UTC)
        calls.clear()
        site_stamped.clear()
        second = [
            _place("Alpha", site_checked_at=checked_at, website="https://alpha.example.gov"),
            _place("Beta", site_checked_at=checked_at, website="https://beta.example.gov"),
            _place("Gamma", site_checked_at=None, website="https://gamma.example.gov"),
        ]
        asyncio.run(
            mod.discover_channels(
                second,
                "AL",
                recheck_after_days=60,
                on_checked=lambda row: channel_stamped.append(row["county_name"]),
                on_site_checked=lambda row: site_stamped.append(row["county_name"]),
            )
        )
        by_name = {call["county_name"]: call for call in calls}
        assert set(by_name) == {"Alpha", "Beta", "Gamma"}
        assert by_name["Alpha"]["skip_website_scrape"] is True
        assert by_name["Beta"]["skip_website_scrape"] is True
        assert by_name["Alpha"]["homepage_url"] == "https://alpha.example.gov"
        assert by_name["Gamma"]["skip_website_scrape"] is False
        assert by_name["Gamma"]["homepage_url"] == "https://gamma.example.gov"
        assert site_stamped == ["Gamma"]
        assert channel_stamped == []
    finally:
        monkeypatch.undo()


def test_a_site_check_older_than_the_window_is_fetched_again() -> None:
    calls: list[bool] = []

    class FakeDiscovery:
        def __init__(self) -> None:
            self.api_calls_skipped = 0

        async def __aenter__(self) -> FakeDiscovery:
            return self

        async def __aexit__(self, *_a: object) -> None:
            return None

        async def discover_channels(self, **kw: Any) -> list[dict[str, Any]]:
            calls.append(bool(kw["skip_website_scrape"]))
            return [
                {
                    "channel_id": "UCold",
                    "channel_url": "https://www.youtube.com/channel/UCold",
                    "channel_title": "Old",
                    "discovery_method": "youtube_api",
                }
            ]

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    try:
        stamped: list[str] = []
        site_stamped: list[str] = []
        asyncio.run(
            mod.discover_channels(
                [_place("Old", site_checked_at=datetime.now(UTC) - timedelta(days=90), website="https://old.example.gov")],
                "AL",
                recheck_after_days=60,
                on_checked=lambda row: stamped.append(row["county_name"]),
                on_site_checked=lambda row: site_stamped.append(row["county_name"]),
            )
        )
        assert calls == [False]
        assert site_stamped == ["Old"]
        assert stamped == ["Old"]
    finally:
        monkeypatch.undo()


def test_discover_one_state_records_a_finished_website_check(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    row = _place("Alpha", site_checked_at=None, website="https://alpha.example.gov")

    def fake_fetch(*_a: object, **kw: Any) -> list[dict[str, Any]]:
        return [row] if kw.get("entity") == "counties" else []

    async def fake_discover(rows: list[dict[str, Any]], _state: str, **kw: Any) -> list[dict[str, Any]]:
        assert kw["recheck_after_days"] == 60
        kw["on_site_checked"](rows[0])
        return []

    site_calls: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "fetch_missing_jurisdictions", fake_fetch)
    monkeypatch.setattr(mod, "discover_channels", fake_discover)
    class _Conn:
        def close(self) -> None:
            return None

    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: _Conn())
    monkeypatch.setattr(mod, "stamp_site_checked", lambda *_a, **kw: site_calls.append(kw) or True)
    monkeypatch.setattr(mod, "stamp_channel_checked", lambda *_a, **_kw: True)
    monkeypatch.setattr(mod, "write_csv", lambda *_a, **_kw: None)

    assert mod.discover_one_state(
        "AL",
        "postgresql://x",
        output=str(tmp_path / "out.csv"),
        multi=False,
        skip_homepage_scrape=False,
        entities=("counties",),
    ) == 0
    assert site_calls == [{"state_code": "AL", "geoid": "AL", "entity": "counties"}]


def test_skip_website_scrape_does_not_fetch_the_town_site(monkeypatch: pytest.MonkeyPatch) -> None:
    discovery = YouTubeChannelDiscovery(youtube_api_key=None)
    discovery.api_key = None
    discovery.key_pool._entries = []
    fetched: list[str] = []

    def no_patterns(*_a: object, **_kw: object) -> list[str]:
        return []

    async def scrape(url: str) -> list[str]:
        fetched.append(url)
        return []

    async def run() -> None:
        monkeypatch.setattr(discovery, "_generate_handle_patterns", no_patterns)
        monkeypatch.setattr(discovery, "_scrape_website_for_channels", scrape)
        try:
            await discovery.discover_channels(
                None,
                "AL",
                county_name="Alpha County",
                homepage_url="https://alpha.example.gov",
                skip_website_scrape=True,
            )
            assert fetched == []
            await discovery.discover_channels(
                None,
                "AL",
                county_name="Alpha County",
                homepage_url="https://alpha.example.gov",
            )
            assert fetched == ["https://alpha.example.gov"]
        finally:
            await discovery.close()

    asyncio.run(run())
