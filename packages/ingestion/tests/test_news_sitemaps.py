"""News sitemap loader (#1683) on recorded-shape fixtures: no network, no database."""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest
from ingestion.data_centers import news_feeds
from ingestion.news import gdelt_gkg
from ingestion.news import sitemaps as sm

FIXTURES = Path(__file__).parent / "fixtures" / "news"
SEEDS = news_feeds.default_seed_path().parent


@pytest.fixture(scope="module")
def patterns():
    return gdelt_gkg.keyword_regex(gdelt_gkg.load_topics())


class _Resp:
    def __init__(self, status: int, content: bytes = b""):
        self.status_code = status
        self.content = content


class FakeFetcher:
    """Serves fixture files by URL; records what was asked."""

    def __init__(self, robots_sitemaps: list[str], pages: dict[str, _Resp], disallowed: set[str] = frozenset()):
        self.robots_sitemaps = robots_sitemaps
        self.pages = pages
        self.disallowed = disallowed
        self.asked: list[str] = []

    def sitemaps(self, url: str) -> list[str]:
        return list(self.robots_sitemaps)

    def get(self, url: str) -> _Resp:
        if url in self.disallowed:
            raise PermissionError(f"robots.txt disallows {url}")
        self.asked.append(url)
        return self.pages.get(url, _Resp(404))


OUTLET = sm.Outlet("example-news", "Example News", "https://news.example.com", "AL")
INDEX = (FIXTURES / "sitemap_index.xml").read_bytes()
NEWS = (FIXTURES / "sitemap_news.xml").read_bytes()


def test_parses_a_news_urlset_keeping_only_entries_with_a_news_title():
    parsed = sm.parse_sitemap(NEWS, "https://news.example.com/sitemap-news-1.xml")
    assert parsed.kind == "urlset" and parsed.urls == 3
    assert [e.title for e in parsed.entries] == ["Council delays vote on data center rezoning",
                                                 "High school football roundup"]
    first = parsed.entries[0]
    assert first.published_at == datetime(2026, 12, 3, 20, 5, tzinfo=UTC)
    assert first.language == "en" and first.keywords == ["data centers", "zoning"]
    assert parsed.entries[1].published_at == datetime(2026, 12, 3, tzinfo=UTC)


def test_parses_an_index_and_reads_news_children_first():
    parsed = sm.parse_sitemap(INDEX, "https://news.example.com/sitemap.xml")
    assert parsed.kind == "index" and len(parsed.children) == 2
    assert sm.news_first(parsed.children, 1) == ["https://news.example.com/sitemap-news-1.xml"]


def test_not_xml_is_unknown_not_an_error():
    assert sm.parse_sitemap(b"<html>Just a moment...", "u").kind == "unknown"


def test_keep_rule_is_a_whole_word_topic_keyword_in_the_title(patterns):
    parsed = sm.parse_sitemap(NEWS, "u")
    sm.mark_topics(parsed.entries, patterns)
    assert parsed.entries[0].query_ids == ["data-centers"]
    assert parsed.entries[1].query_ids == []


def test_reads_robots_sitemaps_then_one_level_of_index(patterns):
    f = FakeFetcher(
        ["https://news.example.com/sitemap.xml"],
        {
            "https://news.example.com/sitemap.xml": _Resp(200, INDEX),
            "https://news.example.com/sitemap-news-1.xml": _Resp(200, NEWS),
            "https://news.example.com/sitemap-pages.xml": _Resp(200, INDEX),  # an index in an index: not followed
        },
    )
    res = sm.read_outlet(f, OUTLET, patterns)
    assert res.stopped is None
    assert len(res.entries) == 2 and [e.url for e in res.kept()] == [
        "https://news.example.com/2026/12/03/council-delays-vote-on-data-center-rezoning/"]
    assert f.asked.count("https://news.example.com/sitemap-pages.xml") == 1  # read, but its children are not


def test_a_robots_disallowed_sitemap_is_never_fetched(patterns):
    url = "https://news.example.com/sitemap-news-1.xml"
    f = FakeFetcher([url], {url: _Resp(200, NEWS)}, disallowed={url})
    res = sm.read_outlet(f, OUTLET, patterns)
    assert res.entries == [] and f.asked == []


@pytest.mark.parametrize("status", [403, 429])
def test_a_403_or_429_stops_that_host_for_the_run(patterns, status):
    first = "https://news.example.com/sitemap-news-1.xml"
    second = "https://news.example.com/sitemap-news-2.xml"
    f = FakeFetcher([first, second], {first: _Resp(status), second: _Resp(200, NEWS)})
    stopped: set[str] = set()
    res = sm.read_outlet(f, OUTLET, patterns, stopped)
    assert res.stopped and str(status) in res.stopped
    assert f.asked == [first] and stopped == {"news.example.com"}
    # the next outlet on the same host is not asked at all
    again = sm.read_outlet(f, OUTLET, patterns, stopped)
    assert again.stopped and f.asked == [first]


def test_item_rows_land_with_source_outlet_and_raw_keys(patterns):
    pytest.importorskip("psycopg2")
    f = FakeFetcher([], {})
    res = sm.OutletResult(OUTLET, entries=sm.parse_sitemap(NEWS, "https://news.example.com/s.xml").entries)
    sm.mark_topics(res.entries, patterns)
    rows = sm.item_rows([res, res])  # the same URL twice lands once
    assert len(rows) == 1 and f.asked == []
    row = dict(zip(sm.store.ITEM_COLUMNS, rows[0]))
    assert row["source"] == "news_sitemap" and row["outlet_key"] == "example-news"
    assert row["published_at"] == datetime(2026, 12, 3, 20, 5, tzinfo=UTC)
    assert set(row["raw"].adapted) == set(sm.RAW_KEYS)


def test_seeds_every_feed_has_an_outlet_and_a_feed_kind():
    with (SEEDS / "news_outlet.csv").open(newline="", encoding="utf-8") as fh:
        outlets = list(csv.DictReader(fh))
    keys = [o["outlet_key"] for o in outlets]
    assert len(keys) == len(set(keys)) and all(keys)
    feeds = news_feeds.read_feed_seed()
    assert all(f.outlet_key in keys for f in feeds)
    assert {f.feed_kind for f in feeds} <= {"rss", "news_sitemap", "podcast_rss"}
    # Every feed has an outlet; news_outlet.csv may also list curated archive.org outlets (#4976).
    assert {f.outlet_key for f in feeds} <= set(keys)
    assert all(o["transcribe"] == "false" and not o["license"] and not o["transcript_rights"] for o in outlets)


def test_read_outlets_takes_only_enabled_outlets_with_a_site():
    outlets = sm.read_outlets()
    feeds = news_feeds.read_feed_seed()
    enabled = {f.outlet_key for f in feeds if f.enabled}
    assert outlets and {o.outlet_key for o in outlets} <= enabled
    assert all(o.website_url.startswith("https://") for o in outlets)
    assert "spectrum-news" not in {o.outlet_key for o in outlets}  # listed, but its only row is disabled


def test_a_sitemap_row_is_not_read_by_the_rss_loader():
    feed = news_feeds.LocalNewsFeed("x", "X", "AL", "https://x.example/news-sitemap.xml", robots_allowed=True,
                                    feed_kind="news_sitemap")
    assert not feed.usable


def test_a_gzipped_sitemap_is_read_and_an_oversized_one_is_not(patterns, monkeypatch):
    import gzip

    url = "https://news.example.com/sitemap-news.xml.gz"
    f = FakeFetcher([url], {url: _Resp(200, gzip.compress(NEWS))})
    assert len(sm.read_outlet(f, OUTLET, patterns).entries) == 2
    monkeypatch.setattr(sm, "MAX_SITEMAP_BYTES", 100)
    assert sm.read_outlet(FakeFetcher([url], {url: _Resp(200, gzip.compress(NEWS))}), OUTLET, patterns).entries == []
