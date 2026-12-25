"""#5154: Discover's website read records known meeting platform links with no extra page fetched."""

from __future__ import annotations

import asyncio
from typing import Self
from urllib.parse import urlparse

import pytest
from scrapers.youtube.youtube_channel_discovery import SiteRead, YouTubeChannelDiscovery


def test_records_known_meeting_platform_links_and_ignores_lookalikes() -> None:
    html = """
    <html><body>
      <a href="https://tuscaloosa.granicus.com/ViewPublisher.php?view_id=1">Council Video</a>
      <a href="https://example.gov/videos/">Our videos</a>
      <a href="https://example.gov/portal/">Resident portal</a>
      <a href="https://facebook.com/city">Facebook</a>
      <a href="https://city.legistar.com/Calendar.aspx">Legistar</a>
      <a href="https://tuscaloosa.granicus.com/ViewPublisher.php?view_id=1">Duplicate Granicus</a>
      <a href="https://agency.powerdms.com/public/123/login">PowerDMS login</a>
    </body></html>
    """
    links = YouTubeChannelDiscovery.extract_meeting_platform_links(html, "https://example.gov/")
    platforms = [p for p, _ in links]
    urls = [u for _, u in links]

    hosts = [urlparse(u).hostname for u in urls]
    assert "granicus" in platforms
    assert "legistar" in platforms
    assert len(links) == 2
    assert "facebook.com" not in hosts
    assert not any("/videos/" in u for u in urls)
    assert not any("/portal/" in u for u in urls)
    assert not any("/login" in u for u in urls)


def test_read_site_populates_meeting_links_with_no_extra_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    d = YouTubeChannelDiscovery.__new__(YouTubeChannelDiscovery)
    fetches: list[str] = []

    async def fake_fetch(url: str) -> tuple[str, str]:
        fetches.append(url)
        html = (
            '<html><a href="https://www.youtube.com/@CityOfficial">YT</a>'
            '<a href="https://city.swagit.com/videos/12345">Meetings</a></html>'
        )
        return html, ""

    monkeypatch.setattr(d, "_fetch_page_html", fake_fetch)
    site: SiteRead = asyncio.run(d.read_site("https://city.example.gov/"))

    assert fetches == ["https://city.example.gov/"]
    assert any(p == "swagit" for p, _ in site.meeting_links)
    assert len(site.channels) == 1


def test_record_meeting_links_from_site_read_writes_platform_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.meeting_pages import find

    captured: list[find.FoundMeetingPage] = []

    def fake_upsert(conn: object, findings: list[find.FoundMeetingPage]) -> int:
        captured.extend(findings)
        return len(findings)

    monkeypatch.setattr(find, "upsert_findings", fake_upsert)
    count = find.record_meeting_links_from_site_read(
        object(),
        "tuscaloosa_0177256",
        "https://tuscaloosa.com/",
        [("granicus", "https://tuscaloosa.granicus.com/ViewPublisher.php?view_id=1")],
    )
    assert count == 1
    assert captured[0].kind == "platform"
    assert captured[0].platform == "granicus"
    assert captured[0].jurisdiction_id == "tuscaloosa_0177256"
    assert captured[0].found_on == "https://tuscaloosa.com/"


@pytest.mark.parametrize(("distinct_dates", "expected"), [(0, False), (1, False), (2, True), (5, True)])
def test_has_recent_platform_meetings_threshold(distinct_dates: int, expected: bool) -> None:
    from scrapers.meeting_pages.find import has_recent_platform_meetings

    class _FakeCursor:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def execute(self, sql: str, params: tuple[object, ...]) -> None:
            seen_sql.append(sql)
            self.params = params

        def fetchone(self) -> tuple[int]:
            return (distinct_dates,)

    class _FakeConn:
        def cursor(self) -> _FakeCursor:
            return _FakeCursor()

    seen_sql: list[str] = []
    assert has_recent_platform_meetings(_FakeConn(), "j-1") is expected
    assert "meeting_date <= CURRENT_DATE" in seen_sql[0]


def test_platform_targets_from_links_builds_discover_website_targets() -> None:
    from scrapers.meeting_pages import find

    targets = find.platform_targets_from_links(
        [
            {
                "jurisdiction_id": "tuscaloosa_0177256",
                "state_code": "AL",
                "platform": "granicus",
                "url": "https://tuscaloosa.granicus.com/ViewPublisher.php?view_id=1",
            },
            {
                "jurisdiction_id": "foo_0100001",
                "state_code": "AL",
                "platform": "legistar",
                "url": "https://foo.legistar.com/Calendar.aspx",
            },
            {
                "jurisdiction_id": "bar_0100002",
                "state_code": "AL",
                "platform": "unknown_vendor",
                "url": "https://bar.example.gov/meetings",
            },
        ]
    )
    assert [(t.platform, t.portal, t.found_via) for t in targets] == [
        ("granicus", "tuscaloosa.granicus.com", "discover_website"),
        ("legistar", "foo", "discover_website"),
    ]


def test_discover_channels_skips_youtube_search_when_platform_has_recent_meetings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scrapers.youtube import load_missing_county_channels as mod

    called_discover: list[str] = []
    checked: list[str] = []

    class _FakeDiscovery:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.last_phase_seconds: dict[str, float] = {}

        api_calls_skipped = 0
        vidnav_searches_finished = 0

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def discover_channels(self, *, city_name: str | None = None, county_name: str | None = None, **kwargs: object) -> list[dict[str, object]]:
            called_discover.append(city_name or county_name or "")
            return []

        async def read_site(self, url: str) -> SiteRead:
            return SiteRead(channels=[], meeting_links=[])

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", _FakeDiscovery)
    rows = [
        {"jurisdiction_id": "j-platform", "county_name": "Alpha", "jurisdiction_type": "city", "website_url": ""},
        {"jurisdiction_id": "j-none", "county_name": "Beta", "jurisdiction_type": "city", "website_url": ""},
    ]

    asyncio.run(
        mod.discover_channels(
            rows,
            "AL",
            skip_homepage_scrape=True,
            on_checked=lambda r: checked.append(str(r["jurisdiction_id"])),
            has_platform_meetings=lambda jid: jid == "j-platform",
        )
    )
    assert called_discover == ["Beta"]
    assert "j-platform" in checked


def test_discover_channels_sites_only_does_not_skip_on_platform_meetings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scrapers.youtube import load_missing_county_channels as mod

    called_discover: list[str] = []

    class _FakeDiscovery:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.last_phase_seconds: dict[str, float] = {}

        api_calls_skipped = 0
        vidnav_searches_finished = 0

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def discover_channels(self, *, city_name: str | None = None, county_name: str | None = None, **kwargs: object) -> list[dict[str, object]]:
            called_discover.append(city_name or county_name or "")
            return []

        async def read_site(self, url: str) -> SiteRead:
            return SiteRead(channels=[], meeting_links=[])

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", _FakeDiscovery)
    rows = [
        {"jurisdiction_id": "j-platform", "county_name": "Alpha", "jurisdiction_type": "city", "website_url": ""},
    ]

    asyncio.run(
        mod.discover_channels(
            rows,
            "AL",
            skip_homepage_scrape=True,
            sites_only=True,
            has_platform_meetings=lambda jid: True,
        )
    )
    assert called_discover == ["Alpha"]


def test_run_platform_links_before_search_reads_links_then_search_skips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scrapers.meeting_pages import find
    from scrapers.youtube import load_missing_county_channels as mod

    read_urls: list[str] = []
    have_recent: set[str] = set()

    def fake_read(rows: list[dict[str, object]], *, dsn: str | None = None, apply: bool = True, **kwargs: object) -> dict[str, object]:
        for r in rows:
            read_urls.append(str(r["url"]))
            have_recent.add(str(r["jurisdiction_id"]))
        return {"portals": len(rows), "meetings": 3}

    monkeypatch.setattr(find, "read_discovered_platform_links", fake_read)

    summary = mod.run_platform_links_before_search(
        [
            {
                "jurisdiction_id": "j-alpha",
                "state_code": "AL",
                "platform": "granicus",
                "url": "https://alpha.granicus.com/ViewPublisher.php?view_id=1",
            }
        ],
        dsn="postgresql://unused",
        apply=True,
    )
    assert summary == {"portals": 1, "meetings": 3}
    assert read_urls == ["https://alpha.granicus.com/ViewPublisher.php?view_id=1"]
    assert "j-alpha" in have_recent

    called_discover: list[str] = []

    class _FakeDiscovery:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.last_phase_seconds: dict[str, float] = {}

        api_calls_skipped = 0
        vidnav_searches_finished = 0

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def discover_channels(self, *, city_name: str | None = None, county_name: str | None = None, **kwargs: object) -> list[dict[str, object]]:
            called_discover.append(city_name or county_name or "")
            return []

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", _FakeDiscovery)
    asyncio.run(
        mod.discover_channels(
            [{"jurisdiction_id": "j-alpha", "county_name": "Alpha", "jurisdiction_type": "city", "website_url": ""}],
            "AL",
            skip_homepage_scrape=True,
            has_platform_meetings=lambda jid: jid in have_recent,
        )
    )
    assert called_discover == []


def test_run_platform_links_before_search_skips_when_apply_is_false(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.meeting_pages import find
    from scrapers.youtube import load_missing_county_channels as mod

    called = False

    def fail_if_called(*args: object, **kwargs: object) -> dict[str, object]:
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(find, "read_discovered_platform_links", fail_if_called)
    out = mod.run_platform_links_before_search(
        [{"jurisdiction_id": "j-1", "state_code": "AL", "platform": "granicus", "url": "https://a.granicus.com/"}],
        apply=False,
    )
    assert called is False
    assert out.get("skipped") is True
