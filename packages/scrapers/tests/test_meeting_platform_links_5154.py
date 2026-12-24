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
            self.params = params

        def fetchone(self) -> tuple[int]:
            return (distinct_dates,)

    class _FakeConn:
        def cursor(self) -> _FakeCursor:
            return _FakeCursor()

    assert has_recent_platform_meetings(_FakeConn(), "j-1") is expected
