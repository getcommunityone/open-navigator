"""robots.txt keeps search engines and asks SEO tools and AI crawlers to stay out (#3541)."""

from __future__ import annotations

from pathlib import Path
from urllib.robotparser import RobotFileParser

import pytest

ROBOTS = Path(__file__).resolve().parents[1] / "web_app" / "public" / "robots.txt"
SITE = "https://www.communityone.com"
BLOCKED = (
    "AhrefsBot",
    "SemrushBot",
    "MJ12bot",
    "DotBot",
    "GPTBot",
    "CCBot",
    "Bytespider",
    "ClaudeBot",
    "PerplexityBot",
    "Amazonbot",
    "PetalBot",
    "DataForSeoBot",
    "BLEXBot",
)


@pytest.fixture(scope="module")
def robots() -> RobotFileParser:
    rp = RobotFileParser()
    rp.parse(ROBOTS.read_text().splitlines())
    return rp


@pytest.mark.parametrize("agent", ["Googlebot", "Bingbot", "DuckDuckBot"])
def test_search_engines_keep_the_site(robots, agent):
    for path in ("/", "/meetings/123", "/topics/housing", "/sitemap.xml"):
        assert robots.can_fetch(agent, f"{SITE}{path}"), (agent, path)
    for path in ("/api/topics", "/auth/login", "/profile", "/settings"):
        assert not robots.can_fetch(agent, f"{SITE}{path}"), (agent, path)


@pytest.mark.parametrize("agent", BLOCKED)
def test_seo_and_ai_crawlers_are_asked_to_stay_out(robots, agent):
    for path in ("/", "/meetings/123", "/sitemap.xml"):
        assert not robots.can_fetch(agent, f"{SITE}{path}"), (agent, path)


def test_sitemaps_are_still_listed(robots):
    assert f"{SITE}/sitemap.xml" in (robots.site_maps() or [])
