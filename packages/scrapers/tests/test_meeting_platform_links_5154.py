"""#5154: Discover's website read records known meeting platform links with no extra page fetched."""

from __future__ import annotations

import asyncio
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
