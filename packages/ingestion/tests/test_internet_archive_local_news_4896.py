"""Tests for ingestion.internet_archive.local_news (#4896): no network, no database."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from ingestion.internet_archive import local_news as ln


@pytest.fixture(autouse=True)
def _no_home_line(monkeypatch):
    """A made-up refused connection never sends a real request over the home line."""
    monkeypatch.setenv("OPEN_NAVIGATOR_DIRECT_FALLBACK", "0")


def test_seed_list_keys_hosts_and_excludes_competitors():
    lines = [
        "http://aberdeennews.com/",
        "https://www.aberdeennews.com/news",  # same host: one site
        "4bcaonline.com",
        "https://patch.com/alabama/tuscaloosa",  # competitor: excluded (#4962)
        "https://patch.com/georgia/atlanta/",  # competitor: excluded (#4962)
        "https://americansentiment.com/",  # competitor: excluded (#4962)
        "https://openpublica.com/",  # explicitly allowed (#4962)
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
        "openpublica.com",
        "yaleexpositor.wixsite.com/the-yale-expositor",
        "liherald.com",
    ]
    assert seeds[1].site_url == "http://4bcaonline.com/"
    assert ln.is_excluded_host("patch.com/alabama/tuscaloosa") is True
    assert ln.is_excluded_host("sub.patch.com") is True
    assert ln.is_excluded_host("openpublica.com") is False
    assert ln.is_excluded_host("seattletimes.com") is False


def test_select_sites_allows_extra_non_competitor_domains():
    seeds = ln.parse_seed_list("https://ajc.com/\nhttps://seattletimes.com/")
    got = ln.select_sites(
        seeds,
        ["ajc.com", "tuscaloosathread.com", "patch.com/alabama/tuscaloosa"],
    )
    assert [s.site_key for s in got] == ["ajc.com", "tuscaloosathread.com"]
    assert got[1].site_url == "https://tuscaloosathread.com/"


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
        ("https://example.com/story/city-council-approves-new-budget?utm=x", True),
        ("https://example.com/uploads/city-council-approves-new-budget.jpg", False),
    ],
)
def test_article_url_rule(url, ok):
    assert ln.is_article_url(url) is ok


def test_date_from_url():
    url = "https://www.tuscaloosanews.com/story/news/local/2026/12/15/city-council-approves-new-budget/7712345/"
    assert ln.date_in_url(url) == date(2026, 12, 15)
    assert ln.date_in_url("https://x.com/news/school-board-sets-tax-rate") is None


def test_pick_stamps_spreads_reads_and_keeps_the_last_capture_before():
    stamps = ["20261115000000", "20261120000000"] + [
        f"202612{d:02d}120000" for d in range(1, 21)
    ]
    before, chosen = ln.pick_stamps(stamps, date(2026, 11, 22), reads=3)
    assert before == "20261120000000"
    assert chosen == ["20261220120000", "20261210120000", "20261201120000"]
    assert ln.pick_stamps(["20261101000000"], date(2026, 11, 22)) == (
        "20261101000000",
        [],
    )


HOME = """<html><head><title>Example Gazette | Springfield, MO</title></head><body>
<a href="/2026/12/14/council-approves-new-park-plan/">Council approves new park plan for downtown</a>
<a href="https://www.example.com/news/county-commission-tables-zoning-vote">County commission tables zoning vote</a>
<a href="/news/evergreen-guide-to-local-parks">Your guide to all the local parks</a>
<a href="/tag/county-commission-news-today">County commission news today and more</a>
<a href="https://other.com/news/some-other-site-story-here">Some other site story here</a>
<a href="/news/county-commission-tables-zoning-vote">Read more</a>
</body></html>"""
OLD_HOME = '<a href="/news/evergreen-guide-to-local-parks">Your guide to all the local parks</a>'


def test_links_on_page_keeps_own_story_links_with_their_text():
    seed = ln.parse_seed_list("https://example.com/")[0]
    assert ln.links_on_page(HOME, seed) == {
        "https://example.com/2026/12/14/council-approves-new-park-plan": "Council approves new park plan for downtown",
        "https://example.com/news/county-commission-tables-zoning-vote": "County commission tables zoning vote",
        "https://example.com/news/evergreen-guide-to-local-parks": "Your guide to all the local parks",
    }
    scoped = ln.Seed(
        site_url="https://example.org/alabama/tuscaloosa",
        host="example.org",
        path="/alabama/tuscaloosa",
        site_key="example.org/alabama/tuscaloosa",
    )
    page = (
        '<a href="/alabama/tuscaloosa/city-council-sets-new-budget">City council sets new budget</a>'
        '<a href="/georgia/atlanta/city-council-sets-new-budget">Atlanta council sets new budget</a>'
    )
    assert list(ln.links_on_page(page, scoped)) == [
        "https://example.org/alabama/tuscaloosa/city-council-sets-new-budget"
    ]


def test_links_on_page_reads_headlines_from_embedded_page_data():
    seed = ln.parse_seed_list("http://seattletimes.com/")[0]
    page = (
        '<script>{"stories":[{"headline":"Rep. Adam Smith returns to power with new views",'
        '"authors":[{"title":"Seattle Times D.C. correspondent"}],'
        '"permalink":"https:\\/\\/www.seattletimes.com\\/seattle-news\\/politics\\/rep-adam-smith-returns-to-power\\/"},'
        '{"headlines":{"basic":"County council delays vote on the transit levy"},'
        '"canonical_url":"/seattle-news/politics/county-council-delays-transit-levy-vote/"}]}</script>'
        '<a href="/seattle-news/">Local News</a>'
    )
    assert ln.links_on_page(page, seed) == {
        "https://seattletimes.com/seattle-news/politics/rep-adam-smith-returns-to-power": (
            "Rep. Adam Smith returns to power with new views"
        ),
        "https://seattletimes.com/seattle-news/politics/county-council-delays-transit-levy-vote": (
            "County council delays vote on the transit levy"
        ),
    }


def _wayback_handler(pages: dict[str, str], stamps: str):
    def handler(request: httpx.Request) -> httpx.Response:
        if "/cdx/" in request.url.path:
            return httpx.Response(200, text=stamps)
        for stamp, body in pages.items():
            if f"/web/{stamp}id_/" in str(request.url):
                return httpx.Response(200, text=body)
        return httpx.Response(404)

    return handler


def test_read_site_drops_stories_already_up_before_the_window():
    seed = ln.parse_seed_list("https://example.com/")[0]
    handler = _wayback_handler(
        {"20261215101010": HOME, "20261118000000": OLD_HOME},
        "20261118000000\n20261215101010\n",
    )
    wb = ln.Wayback(
        httpx.Client(transport=httpx.MockTransport(handler)),
        delay=0,
        sleep=lambda s: None,
    )
    home, arts = ln.read_site(wb, seed, date(2026, 11, 22))
    assert home.title == "Example Gazette | Springfield, MO" and home.articles == 2
    by_url = {a.url: a for a in arts}
    assert set(by_url) == {
        "https://example.com/2026/12/14/council-approves-new-park-plan",
        "https://example.com/news/county-commission-tables-zoning-vote",
    }
    park = by_url["https://example.com/2026/12/14/council-approves-new-park-plan"]
    assert park.published_on == "2026-12-14" and park.capture_at.startswith(
        "2026-12-15T10:10:10"
    )
    assert (
        park.wayback_url
        == "https://web.archive.org/web/20261215101010/https://example.com/"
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
    "status,headers", [(429, {}), (429, {"Retry-After": "3600"})]
)
def test_wayback_stops_on_untimed_or_long_429(status, headers):
    client, _ = _client([(status, headers)])
    with pytest.raises(ln.Blocked):
        ln.Wayback(client, delay=0, sleep=lambda s: None).get(
            "https://web.archive.org/x"
        )


def test_wayback_skips_isolated_403_and_stops_on_consecutive_403s():
    # Isolated per-site 403 (e.g. robots-excluded domains like app.com) returns 403 and resets on 200.
    client, _ = _client([(403, {}), (200, {}), (403, {}), (403, {}), (403, {})])
    wb = ln.Wayback(client, delay=0, sleep=lambda s: None)
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 403
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 200
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 403
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 403
    with pytest.raises(ln.Blocked):
        wb.get("https://web.archive.org/cdx/search/cdx")


def test_wayback_cools_down_once_on_refused_connections_then_stops():
    slept: list[float] = []
    outcomes: list[Exception | int] = [
        httpx.ConnectError("refused"),
        httpx.ConnectTimeout("timed out"),
        httpx.ConnectError("refused"),
        200,
        httpx.ConnectError("refused"),
        httpx.ConnectError("refused"),
        httpx.ConnectTimeout("timed out"),
    ]
    idx = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal idx
        item = outcomes[idx]
        idx += 1
        if isinstance(item, Exception):
            raise item
        return httpx.Response(item, text="ok")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    wb = ln.Wayback(client, delay=0, sleep=slept.append)

    for _ in range(ln.CONNECT_FAILS):
        with pytest.raises((httpx.ConnectError, httpx.ConnectTimeout)):
            wb.get("https://web.archive.org/cdx/search/cdx")
    assert slept == [ln.COOLDOWN]

    # A successful response resets the consecutive counter.
    assert wb.get("https://web.archive.org/cdx/search/cdx").status_code == 200

    for _ in range(ln.CONNECT_FAILS - 1):
        with pytest.raises((httpx.ConnectError, httpx.ConnectTimeout)):
            wb.get("https://web.archive.org/cdx/search/cdx")
    with pytest.raises(ln.Blocked):
        wb.get("https://web.archive.org/cdx/search/cdx")
    assert slept == [ln.COOLDOWN]


def test_wayback_enforces_default_delay_pace():
    assert ln.DELAY == 2.5
    assert ln.CONNECT_FAILS == 3
    assert ln.COOLDOWN == 600.0
    slept: list[float] = []
    client, _ = _client([(200, {}), (200, {})])
    wb = ln.Wayback(client, sleep=slept.append)
    wb.get("https://web.archive.org/cdx/search/cdx")
    wb.get("https://web.archive.org/cdx/search/cdx")
    assert len(slept) == 1
    assert 0 < slept[0] <= ln.DELAY


def test_run_wayback_writes_partial_output_and_exits_3_when_blocked(tmp_path):
    inner = _wayback_handler({"20261215101010": HOME}, "20261215101010\n")

    def handler(request: httpx.Request) -> httpx.Response:
        if "second.com" in str(request.url):
            return httpx.Response(429)
        return inner(request)

    wb = ln.Wayback(
        httpx.Client(transport=httpx.MockTransport(handler)),
        delay=0,
        sleep=lambda s: None,
    )
    seeds = ln.parse_seed_list("https://example.com/\nhttps://second.com/")
    assert ln.run_wayback(seeds, tmp_path, date(2026, 11, 22), wb) == 3
    sites = [json.loads(x) for x in (tmp_path / "sites.jsonl").read_text().splitlines()]
    arts = [
        json.loads(x) for x in (tmp_path / "articles.jsonl").read_text().splitlines()
    ]
    assert [s["site_key"] for s in sites] == ["example.com"]
    assert (
        sites[0]["title"] == "Example Gazette | Springfield, MO"
        and sites[0]["articles"] == 3
    )
    assert "Council approves new park plan for downtown" in {a["title"] for a in arts}


def test_authors_on_page_reads_embedded_bylines_without_crossing_stories():
    seed = ln.parse_seed_list("http://seattletimes.com/")[0]
    page = (
        '<script>{"stories":['
        '{"headline":"Rep. Adam Smith returns to power with new views",'
        '"authors":[{"name":"Jane Reporter"},{"name":"Sam Writer"}],'
        '"permalink":"https:\\/\\/www.seattletimes.com\\/seattle-news\\/politics\\/rep-adam-smith-returns-to-power\\/"},'
        '{"headline":"County council delays vote on the transit levy",'
        '"authors":[{"name":"By Alex Editor"}],'
        '"canonical_url":"/seattle-news/politics/county-council-delays-transit-levy-vote/"}]}</script>'
    )
    assert ln.authors_on_page(page, seed) == {
        "https://seattletimes.com/seattle-news/politics/rep-adam-smith-returns-to-power": (
            "Jane Reporter, Sam Writer"
        ),
        "https://seattletimes.com/seattle-news/politics/county-council-delays-transit-levy-vote": (
            "Alex Editor"
        ),
    }


def test_item_row_uses_the_first_capture_and_url_date():
    a = {
        "site_key": "example.com",
        "url": "https://example.com/2026/12/14/council-approves-new-park-plan",
        "title": "Council approves new park plan",
        "published_on": "2026-12-14",
        "capture_at": "2026-12-15T10:10:10+00:00",
        "wayback_url": "https://web.archive.org/web/1/x",
        "author": "Jane Reporter",
    }
    row = ln.item_row(a)
    assert row[1] == "ia_local_news" and row[3] == "example.com"
    assert row[7] == "2026-12-14T00:00:00+00:00"
    assert row[10] == "2026-12-15T10:10:10+00:00"
    assert row[9].adapted["title_from"] == "link_text"
    assert row[9].adapted["author"] == "Jane Reporter"
