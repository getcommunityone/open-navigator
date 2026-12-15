"""#3375: scrapers.discovery identifies as open-navigator, never as a browser (AGENTS.md, "Scraping").

Every request is captured at the transport (no network). A caller's session that already carries a browser
User-Agent must not leak it into a discovery fetch either.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import requests
import scrapers.discovery as discovery_pkg
from scrapers.discovery import county_municipality_websites as cmw
from scrapers.discovery import http_fetch
from scrapers.discovery import mayor_url_discovery as mud
from scrapers.discovery import website_youtube_search as wys

BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def _is_disguised(ua: str) -> bool:
    return "Mozilla/" in ua and "open-navigator" not in ua


@pytest.fixture
def sent(monkeypatch) -> list[str]:
    """Capture the User-Agent of every requests call; answer 200 with a tiny page."""
    seen: list[str] = []

    def fake_send(self, request, **kwargs):
        seen.append(request.headers.get("User-Agent", ""))
        resp = requests.Response()
        resp.status_code = 200
        resp.url = request.url
        resp._content = b"<html><body><a href='/mayor'>Mayor</a></body></html>"
        resp.encoding = "utf-8"
        resp.request = request
        return resp

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake_send)
    return seen


def _browser_session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = BROWSER
    return s


def test_exported_constant_identifies_as_open_navigator() -> None:
    from core_lib.http import USER_AGENT

    ua = http_fetch.USER_AGENT
    assert ua == USER_AGENT  # the shared short form with the About page as contact (#3561)
    assert "open-navigator" in ua and "communityone.com/about" in ua
    assert "Mozilla" not in ua and "Chrome" not in ua
    assert not hasattr(http_fetch, "BROWSER_USER_AGENT")


@pytest.mark.parametrize("session_factory", [requests.Session, _browser_session])
def test_every_discovery_request_names_open_navigator(sent: list[str], session_factory) -> None:
    home = "https://www.example-county.gov/"
    mud.probe_urls([home + "mayor"], session=session_factory())
    mud.crawl_homepage_anchors(home, session=session_factory())
    mud.discover_county_commission_page_url(home, session=session_factory())
    mud.discover_seed_urls(home, jurisdiction_type="city")
    cmw.discover_county_municipalities_page_url(home, session=session_factory())
    http_fetch.fetch_page_html(home, session_factory(), try_playwright=False)
    wys.search_duckduckgo_for_youtube(home, session=session_factory())
    wys.crawl_website_for_youtube(home, session=session_factory(), max_pages=1)

    assert sent, "expected the discovery helpers to make requests"
    bad = [ua for ua in sent if _is_disguised(ua) or "open-navigator" not in ua]
    assert not bad, f"discovery sent a User-Agent that does not identify as open-navigator: {set(bad)}"


def test_httpx_discovery_clients_name_open_navigator() -> None:
    import asyncio

    from scrapers.discovery.social_media_discovery import SocialMediaDiscovery
    from scrapers.discovery.url_discovery_agent import URLDiscoveryAgent

    for obj in (SocialMediaDiscovery(), URLDiscoveryAgent(gsa_domains=set())):
        ua = obj.client.headers["user-agent"]
        assert "open-navigator" in ua and not _is_disguised(ua), ua
        asyncio.run(obj.client.aclose())


def test_no_discovery_source_hardcodes_a_browser_user_agent() -> None:
    root = Path(discovery_pkg.__file__).parent
    offenders = []
    for path in root.rglob("*.py"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _is_disguised(line):
                offenders.append(f"{path.name}:{n}")
    assert not offenders, offenders
