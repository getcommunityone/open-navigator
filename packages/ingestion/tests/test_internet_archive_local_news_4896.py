"""Tests for ingestion.internet_archive.local_news (#4896): no network, no database."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from ingestion.internet_archive import local_news as ln


def test_seed_list_keys_hosts_and_patch_towns():
    lines = [
        "http://aberdeennews.com/",
        "https://www.aberdeennews.com/news",  # same host: one site
        "4bcaonline.com",
        "https://patch.com/alabama/tuscaloosa",
        "https://patch.com/georgia/atlanta/",
        "https://yaleexpositor.wixsite.com/the-yale-expositor",
        "https://www.liherald.com/all_heralds.html#SeaCliff",
        "",
        "not a url",
    ]
    seeds = ln.parse_seed_list(chr(10).join(lines))
    keys = [s.site_key for s in seeds]
    assert keys == [
        "aberdeennews.com",
        "4bcaonline.com",
        "patch.com/alabama/tuscaloosa",
        "patch.com/georgia/atlanta",
        "yaleexpositor.wixsite.com/the-yale-expositor",
        "liherald.com",
    ]
    assert seeds[1].site_url == "http://4bcaonline.com/"


@pytest.mark.parametrize(
    "url,ok",
    [
        (
            "https://www.tuscaloosanews.com/story/news/local/2026/12/15/city-council-approves-new-budget/7712345/",
            True,
        ),
        (
            "https://patch.com/alabama/tuscaloosa/county-commission-votes-road-repair-plan",
            True,
        ),
        ("https://example.com/news/2026/12/council", False),  # slug too short
        ("https://example.com/tag/city-council-meeting-news", False),
        ("https://example.com/obituaries/john-smith-dies-at-age-90", False),
        ("https://example.com/story/city-council-approves-new-budget?utm=x", False),
        ("https://example.com/uploads/city-council-approves-new-budget.jpg", False),
    ],
)
def test_article_url_rule(url, ok):
    assert ln.is_article_url(url) is ok


def test_headline_and_date_from_url():
    url = "https://www.tuscaloosanews.com/story/news/local/2026/12/15/city-council-approves-new-budget/7712345/"
    assert ln.headline_from_url(url) == "City council approves new budget"
    assert ln.date_in_url(url) == date(2026, 12, 15)
    assert (
        ln.headline_from_url(
            "https://x.com/news/school-board-sets-tax-rate-a1b2c3d4e5.html"
        )
        == "School board sets tax rate"
    )
    assert ln.date_in_url("https://x.com/news/school-board-sets-tax-rate") is None


def test_articles_from_cdx_window_and_prior_captures():
    seed = ln.parse_seed_list("https://example.com/")[0]
    lines = [
        "20261215101010 https://www.example.com/2026/12/14/council-approves-new-park-plan/",
        "20261216101010 https://example.com/2026/12/14/council-approves-new-park-plan",  # later capture, same story
        "20261215101010 https://example.com/2026/10/01/old-story-was-recaptured-again",  # dated before the window
        "20261217101010 https://example.com/news/county-commission-tables-zoning-vote",  # undated, new
        "20261217101010 https://example.com/news/evergreen-guide-to-local-parks",  # undated, seen before
        "20261217101010 https://example.com/tag/county-commission-news-today",  # not an article
        "garbage",
    ]
    prior = {"https://example.com/news/evergreen-guide-to-local-parks"}
    arts = ln.articles_from_cdx(seed, lines, date(2026, 11, 22), prior)
    by_url = {a.url: a for a in arts}
    assert set(by_url) == {
        "https://example.com/2026/12/14/council-approves-new-park-plan",
        "https://example.com/news/county-commission-tables-zoning-vote",
    }
    park = by_url["https://example.com/2026/12/14/council-approves-new-park-plan"]
    assert park.capture_at.startswith("2026-12-15T10:10:10")
    assert park.published_on == "2026-12-14"
    assert (
        park.wayback_url
        == "https://web.archive.org/web/20261215101010/https://www.example.com/2026/12/14/council-approves-new-park-plan/"
    )
    assert (
        by_url[
            "https://example.com/news/county-commission-tables-zoning-vote"
        ].published_on
        is None
    )


def test_parse_home_signals():
    page = """<html><head><title>The Tuscaloosa News | Tuscaloosa, AL</title>
    <meta property="og:site_name" content="The Tuscaloosa News">
    <meta name="description" content="Local news for Tuscaloosa &amp; West Alabama">
    <script type="application/ld+json">{"@graph": [{"@type": "WebSite"},
      {"@type": "NewsMediaOrganization", "address": {"addressLocality": "Tuscaloosa", "addressRegion": "AL"}}]}</script>
    <script type="application/ld+json">{not json</script></head></html>"""
    got = ln.parse_home(page)
    assert got == {
        "title": "The Tuscaloosa News | Tuscaloosa, AL",
        "site_name": "The Tuscaloosa News",
        "description": "Local news for Tuscaloosa & West Alabama",
        "locality": "Tuscaloosa",
        "region": "AL",
    }
    assert ln.parse_home("<html></html>")["locality"] is None


def _client(
    statuses: list[tuple[int, dict[str, str]]],
) -> tuple[httpx.Client, list[str]]:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        status, headers = statuses[min(len(calls), len(statuses)) - 1]
        return httpx.Response(status, headers=headers, text="")

    return httpx.Client(transport=httpx.MockTransport(handler)), calls


def test_wayback_waits_out_one_timed_429_then_stops_on_the_second():
    slept: list[float] = []
    client, calls = _client(
        [(429, {"Retry-After": "30"}), (200, {}), (429, {"Retry-After": "30"})]
    )
    wb = ln.Wayback(client, delay=0, sleep=slept.append)
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 200
    assert 30.0 in slept
    with pytest.raises(ln.Blocked):
        wb.get("https://web.archive.org/cdx/search/cdx")
    assert len(calls) == 3


@pytest.mark.parametrize(
    "status,headers", [(403, {}), (429, {}), (429, {"Retry-After": "3600"})]
)
def test_wayback_stops_on_403_or_untimed_or_long_429(status, headers):
    client, _ = _client([(status, headers)])
    with pytest.raises(ln.Blocked):
        ln.Wayback(client, delay=0, sleep=lambda s: None).get(
            "https://web.archive.org/x"
        )


def test_run_wayback_writes_partial_output_and_exits_3_when_blocked(tmp_path):
    cdx = (
        "20261215101010 https://example.com/2026/12/14/council-approves-new-park-plan\n"
    )
    page = "<title>Example Gazette | Springfield, MO</title>"
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if "second.com" in str(request.url):
            return httpx.Response(403)
        if "/cdx/" in request.url.path:
            return httpx.Response(200, text=cdx)
        return httpx.Response(200, text=page)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    seeds = ln.parse_seed_list("https://example.com/\nhttps://second.com/")
    code = ln.run_wayback(
        seeds,
        tmp_path,
        date(2026, 11, 22),
        ln.Wayback(client, delay=0, sleep=lambda s: None),
    )
    assert code == 3
    sites = [json.loads(x) for x in (tmp_path / "sites.jsonl").read_text().splitlines()]
    arts = [
        json.loads(x) for x in (tmp_path / "articles.jsonl").read_text().splitlines()
    ]
    assert [s["site_key"] for s in sites] == ["example.com"]
    assert (
        sites[0]["title"] == "Example Gazette | Springfield, MO"
        and sites[0]["articles"] == 1
    )
    assert arts[0]["title"] == "Council approves new park plan"


def test_item_row_uses_the_first_capture_and_url_date():
    a = {
        "site_key": "example.com",
        "url": "https://example.com/2026/12/14/council-approves-new-park-plan",
        "title": "Council approves new park plan",
        "published_on": "2026-12-14",
        "capture_at": "2026-12-15T10:10:10+00:00",
        "wayback_url": "https://web.archive.org/web/1/x",
    }
    row = ln.item_row(a)
    assert row[1] == "ia_local_news" and row[3] == "example.com"
    assert row[7] == "2026-12-14T00:00:00+00:00"
    assert row[10] == "2026-12-15T10:10:10+00:00"
    assert row[9].adapted["title_from"] == "url_slug"
