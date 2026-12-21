"""#3561: every fetcher in scrapers, ingestion and core-lib identifies as open-navigator, with one shared constant.

AGENTS.md, "Scraping": identify as open-navigator, never disguise who we are. The shared form names us and points site
owners at the About page, with no scheme or "+": vendor firewalls refuse a User-Agent holding a web address (#3236).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from core_lib.http import USER_AGENT

PACKAGES = Path(__file__).resolve().parents[2]
SOURCES = [PACKAGES / "scrapers" / "src", PACKAGES / "ingestion" / "src", PACKAGES / "core-lib" / "src"]

# A User-Agent literal: a "User-Agent" header or user_agent value given as a string.
_UA_LITERAL = re.compile(
    r"""(?:["']User-Agent["']\s*:\s*|user_agent\s*[=:]\s*|["']user_agent["']\s*:\s*)\(?\s*["']([^"']+)["']""",
    re.IGNORECASE,
)


def _py_files():
    for root in SOURCES:
        for path in root.rglob("*.py"):
            yield path, path.relative_to(root).as_posix()


def test_shared_constant_is_short_honest_and_reachable():
    assert USER_AGENT == "open-navigator/1.0 (communityone.com/about)"
    assert USER_AGENT.split("/")[0] == "open-navigator"  # the robots.txt product token
    assert "http" not in USER_AGENT and "+" not in USER_AGENT and "@" not in USER_AGENT
    assert "Mozilla" not in USER_AGENT


def test_no_fetcher_hard_codes_a_browser_or_unnamed_user_agent():
    offenders = []
    for path, rel in _py_files():
        text = path.read_text(encoding="utf-8")
        for n, line in enumerate(text.splitlines(), 1):
            if "Mozilla/" in line and "MozillaCookieJar" not in line:
                offenders.append(f"{rel}:{n}: browser string")
        for m in _UA_LITERAL.finditer(text):
            if "open-navigator" not in m.group(1).lower():
                offenders.append(f"{rel}: {m.group(1)!r}")
    assert not offenders, offenders


def test_scripts_and_api_never_send_a_browser_or_retired_identity():
    """The frozen scripts and the API's document proxy reach the same sites (#5064)."""
    repo = PACKAGES.parent
    offenders = []
    for root in (repo / "scripts", repo / "api"):
        for path in root.rglob("*.py"):
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if ("Mozilla/" in line and "MozillaCookieJar" not in line) or "OralHealthPolicyBot" in line:
                    offenders.append(f"{path.relative_to(repo).as_posix()}:{n}")
    assert not offenders, offenders


def test_retired_identities_are_gone():
    retired = ("OralHealthPolicyBot", "CommunityOne-Civic-Ingestion-Bot", "CommunityOne/1.0", "Downloader/1.0)")
    found = [
        f"{rel}: {name}"
        for path, rel in _py_files()
        for name in retired
        if name in path.read_text(encoding="utf-8")
    ]
    assert not found, found


@pytest.mark.parametrize(
    "module, attr",
    [
        ("scrapers.discovery.survey_meeting_sources", "USER_AGENT"),
        ("scrapers.discovery.http_fetch", "USER_AGENT"),
        ("scrapers.suiteone.doctext", "_UA"),
        ("scrapers.municipal.council_roster", "DEFAULT_USER_AGENT"),
        ("ingestion.news", "USER_AGENT"),
        ("ingestion.org_events.fetch", "USER_AGENT"),
        ("ingestion.shelters.directory", "USER_AGENT"),
        ("ingestion.data_centers.community_events", "USER_AGENT"),
    ],
)
def test_fetchers_use_the_shared_constant(module, attr):
    import importlib

    assert getattr(importlib.import_module(module), attr) == USER_AGENT


def test_youtube_discover_sends_the_shared_constant():
    import asyncio

    from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

    d = YouTubeChannelDiscovery(youtube_api_key="test-key")
    try:
        assert d.client.headers["user-agent"] == USER_AGENT
    finally:
        asyncio.run(d.close())


def test_base_async_client_defaults_to_the_shared_constant():
    import asyncio

    from core_lib.http import BaseAsyncClient, HttpClientConfig

    async def go():
        async with BaseAsyncClient(HttpClientConfig(base_url="https://example.org", source="t")) as c:
            default = c._client.headers["user-agent"]
        cfg = HttpClientConfig(base_url="https://example.org", source="t", default_headers={"user-agent": "open-navigator/1.0 (x)"})
        async with BaseAsyncClient(cfg) as c:
            own = c._client.headers.get_list("user-agent")
        return default, own

    default, own = asyncio.run(go())
    assert default == USER_AGENT
    assert own == ["open-navigator/1.0 (x)"]  # a source's own value replaces it, never a second header
