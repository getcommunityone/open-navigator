"""#772: a site that embeds the government's videos but never links its channel. No network: oEmbed and pages faked."""

from __future__ import annotations

import asyncio

import pytest
from scrapers.youtube import youtube_channel_discovery as ycd
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


class _Resp:
    def __init__(self, url: str, text: str = "", status_code: int = 200, payload: dict | None = None) -> None:
        self.url = url
        self.text = text
        self.content = text.encode()
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def test_video_ids_from_every_link_form_in_page_order_without_repeats() -> None:
    html = """
    <iframe src="https://www.youtube.com/embed/hNJQew9bCCc?rel=0"></iframe>
    <a href="https://www.youtube.com/watch?v=AAAAAAAAAAA&t=10">watch</a>
    <a href="https://youtu.be/BBBBBBBBBBB">short</a>
    <iframe data-src="https://www.youtube-nocookie.com/embed/CCCCCCCCCCC"></iframe>
    <a href="https://www.youtube.com/watch?feature=share&amp;v=DDDDDDDDDDD">amp</a>
    <a href="https://www.youtube.com/embed/hNJQew9bCCc">again</a>
    <a href="https://www.youtube.com/@coffeecounty3523">a channel, not a video</a>
    <a href="https://www.youtube.com/watch?v=tooShort">not an id</a>
    """
    d = YouTubeChannelDiscovery()
    try:
        assert d._extract_youtube_video_ids_from_html(html) == [
            "hNJQew9bCCc", "AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC", "DDDDDDDDDDD",
        ]
        assert d._extract_youtube_video_ids_from_html("") == []
    finally:
        asyncio.run(d.close())


def test_channel_from_video_id_reads_oembed_author_url_through_the_vpn_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    guarded: list[str] = []
    asked: list[str] = []
    monkeypatch.setattr(ycd, "require_vpn_for_url", lambda url: guarded.append(url))

    async def fake_get(client, url, **kw):
        asked.append(url)
        if "hNJQew9bCCc" in url:
            return _Resp(url, payload={"author_name": "Coffee County", "author_url": "https://www.youtube.com/@coffeecounty3523"})
        return _Resp(url, status_code=401)  # embedding disabled / private

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)

    async def run():
        d = YouTubeChannelDiscovery()
        try:
            return await d._channel_from_video_id("hNJQew9bCCc"), await d._channel_from_video_id("XXXXXXXXXXX")
        finally:
            await d.close()

    found, missing = asyncio.run(run())
    assert found == "https://www.youtube.com/@coffeecounty3523"
    assert missing is None
    assert asked[0].startswith("https://www.youtube.com/oembed?url=") and asked[0].endswith("&format=json")
    assert guarded == asked  # every oEmbed call passed the VPN guard first


def test_vpn_off_stops_the_oembed_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_vpn(url):
        raise ycd.VpnRequiredError("VPN is off")

    monkeypatch.setattr(ycd, "require_vpn_for_url", no_vpn)

    async def run():
        d = YouTubeChannelDiscovery()
        try:
            await d._channel_from_video_id("hNJQew9bCCc")
        finally:
            await d.close()

    with pytest.raises(ycd.VpnRequiredError):
        asyncio.run(run())


def _discover(monkeypatch: pytest.MonkeyPatch, oembed: dict[str, dict], titles: dict[str, str], *, limit: str | None = None):
    homepage = "".join(f'<iframe src="https://www.youtube.com/embed/{v}"></iframe>' for v in oembed)
    homepage = f"<html><body><a href='/about'>About</a>{homepage}</body></html>"
    if limit is not None:
        monkeypatch.setenv("YOUTUBE_EMBED_RESOLVE_MAX", limit)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_generate_handle_patterns", lambda self, *a, **k: [])
    monkeypatch.setattr(ycd, "require_vpn_for_url", lambda url: None)
    oembed_calls: list[str] = []

    async def fake_page(self, url):
        return (homepage, "") if url.rstrip("/") == "https://coffeecounty.us" else (None, "fetch_failed")

    async def fake_oembed_get(client, url, **kw):
        vid = url.split("v%3D", 1)[1].split("&", 1)[0]
        oembed_calls.append(vid)
        return _Resp(url, payload=oembed[vid])

    async def fake_check(self, url, method):
        return {"channel_url": url, "channel_id": "UC" + url.rsplit("@", 1)[-1], "channel_title": titles[url],
                "video_count": 5, "discovery_method": method}

    async def no_site_search(client, url, **kw):
        return _Resp(url, status_code=404)

    async def no_browser(self, url):
        return None

    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_page_html", fake_page)
    monkeypatch.setattr(ycd, "async_get_town_site", no_site_search)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", no_browser)
    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_oembed_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_check_channel_exists", fake_check)

    async def run():
        d = YouTubeChannelDiscovery()
        try:
            return await d.discover_channels(None, "AL", county_name="Coffee County", homepage_url="https://coffeecounty.us/")
        finally:
            await d.close()

    return asyncio.run(run()), oembed_calls


def test_discovery_adds_the_embedded_videos_channel_as_website_embed(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://www.youtube.com/@coffeecounty3523"
    found, calls = _discover(monkeypatch, {"hNJQew9bCCc": {"author_url": url}}, {url: "Coffee County"})
    assert [c["channel_url"] for c in found] == [url]
    assert found[0]["discovery_method"] == "website_embed"
    assert found[0]["embedded_video_id"] == "hNJQew9bCCc"
    assert calls == ["hNJQew9bCCc"]


def test_a_news_stations_embedded_video_is_not_taken_as_the_countys_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    county = "https://www.youtube.com/@coffeecounty3523"
    other = "https://www.youtube.com/@houstoncountyal"
    found, _ = _discover(
        monkeypatch,
        {"AAAAAAAAAAA": {"author_url": other}, "hNJQew9bCCc": {"author_url": county}},
        {other: "Houston County Commission", county: "Coffee County"},
    )
    assert [c["channel_url"] for c in found] == [county]


def test_resolution_is_capped_and_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    vids = {f"VID{i:08d}": {"author_url": f"https://www.youtube.com/@ch{i}"} for i in range(5)}
    titles = {f"https://www.youtube.com/@ch{i}": "Coffee County" for i in range(5)}
    _, calls = _discover(monkeypatch, vids, titles)
    assert len(calls) == 3  # YOUTUBE_EMBED_RESOLVE_MAX default
    found, calls = _discover(monkeypatch, vids, titles, limit="0")
    assert calls == [] and found == []
