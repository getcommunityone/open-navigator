"""The nightly read of local outlets' own feeds (#5673): a mock transport stands in for the hosts. No network, no
database. Outlets, headlines and names here are test fixtures, not records."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
from ingestion.data_centers.community_events import PoliteFetcher
from ingestion.data_centers.news_feeds import LocalNewsFeed
from ingestion.news import outlet_feeds as of

NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)


def rss(*items: tuple[str, str, str]) -> str:
    body = "".join(
        f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate>"
        "<description>The article text, which we never keep.</description></item>"
        for title, link, date in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


DATE = "Tue, 29 Dec 2026 15:00:00 +0000"
COUNCIL = ("City Council approves rezoning", "https://www.example-news.com/council-approves-rezoning/", DATE)


def feed(feed_id: str, url: str, outlet_key: str = "example-news", **kw) -> LocalNewsFeed:
    return LocalNewsFeed(feed_id=feed_id, outlet="Example News", state_code="AL", feed_url=url, robots_allowed=True,
                         outlet_key=outlet_key, **kw)


FIRST = feed("example-main", "https://www.example-news.com/feed/")
SECOND = feed("example-local", "https://www.example-news.com/local/feed/")
OTHER = feed("other-main", "https://other.example.org/rss", outlet_key="other")


class Hosts:
    """Answers by URL; a host with no robots.txt listed answers 404 for it. Records each request."""

    def __init__(self, pages: dict[str, httpx.Response]):
        self.pages = pages
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.pages.get(str(request.url))
        return answer if answer is not None else httpx.Response(404)

    @property
    def urls(self) -> list[str]:
        return [str(r.url) for r in self.requests]


def xml(text: str) -> httpx.Response:
    return httpx.Response(200, text=text, headers={"content-type": "application/rss+xml"})


@pytest.fixture
def fetcher_for(monkeypatch):
    """The real PoliteFetcher, with its own headers, over a mock transport."""
    real = httpx.Client

    def make(pages: dict[str, httpx.Response]) -> tuple[PoliteFetcher, Hosts]:
        hosts = Hosts(pages)
        monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(hosts), **kw))
        return PoliteFetcher(min_interval=0, sleep=lambda _: None), hosts

    return make


def test_reads_only_switched_on_plain_feeds_each_url_once(tmp_path):
    seed = tmp_path / "feeds.csv"
    header = "feed_id,outlet_key,outlet,state_code,feed_kind,feed_url,robots_checked_on,robots_allowed,enabled,note\n"
    seed.write_text(
        header
        + "a,x,X,AL,rss,https://x.example/feed,2026-12-01,true,true,\n"
        + "same-url,x,X,AL,rss,https://x.example/feed,2026-12-01,true,true,\n"
        + "off,x,X,AL,rss,https://x.example/off,2026-12-01,true,false,\n"
        + "robots-no,x,X,AL,rss,https://x.example/no,2026-12-01,false,true,\n"
        + "search,x,X,AL,rss,https://x.example/s?q={term},2026-12-01,true,true,\n"
        + "map,x,X,AL,news_sitemap,https://x.example/sitemap.xml,2026-12-01,true,true,\n",
        encoding="utf-8",
    )
    assert [f.feed_id for f in of.read_feeds(seed)] == ["a"]


def test_the_seed_reads_the_tuscaloosa_thread_feed():
    assert "https://tuscaloosathread.com/feed/" in [f.feed_url for f in of.read_feeds()]


def test_a_new_story_keeps_its_headline_link_and_date_and_no_article_text(fetcher_for):
    fetcher, hosts = fetcher_for({FIRST.feed_url: xml(rss(COUNCIL))})
    [story] = of.read_all(fetcher, [FIRST], NOW)[0].stories
    assert story.title == "City Council approves rezoning"
    assert story.url == "https://example-news.com/council-approves-rezoning"
    assert story.published_at == datetime(2026, 12, 29, 15, tzinfo=UTC)
    [row] = of.item_rows([story])
    assert row[1] == "outlet_rss" and row[3] == "example-news" and row[4] == story.url
    assert row[8] is None and "article text" not in str(row[12].adapted)
    # robots.txt first, then the feed, and never the story's own page
    assert hosts.urls == ["https://www.example-news.com/robots.txt", FIRST.feed_url]
    assert all("open-navigator" in r.headers["user-agent"] for r in hosts.requests)


def test_a_story_in_two_feeds_is_kept_once(fetcher_for):
    tagged = ("City Council approves rezoning", "https://example-news.com/council-approves-rezoning?utm_source=rss", DATE)
    fetcher, _ = fetcher_for({FIRST.feed_url: xml(rss(COUNCIL, COUNCIL)), SECOND.feed_url: xml(rss(tagged))})
    stories = of.unique_stories(of.read_all(fetcher, [FIRST, SECOND], NOW))
    assert [s.feed_id for s in stories] == ["example-main"]


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_that_host_only(fetcher_for, status):
    fetcher, hosts = fetcher_for({
        FIRST.feed_url: httpx.Response(status),
        SECOND.feed_url: xml(rss(COUNCIL)),
        OTHER.feed_url: xml(rss(("Board votes on budget", "https://other.example.org/budget", DATE))),
    })
    results = of.read_all(fetcher, [FIRST, SECOND, OTHER], NOW)
    assert SECOND.feed_url not in hosts.urls and hosts.urls.count(FIRST.feed_url) == 1  # not asked again, not retried
    assert f"HTTP {status}" in results[0].problem and "refused" in results[1].problem
    assert [s.title for s in results[2].stories] == ["Board votes on budget"]


def test_a_bot_check_stops_that_host(fetcher_for):
    check = httpx.Response(200, text="<html><title>Just a moment...</title>challenge-platform</html>",
                           headers={"content-type": "text/html"})
    fetcher, hosts = fetcher_for({FIRST.feed_url: check, SECOND.feed_url: xml(rss(COUNCIL))})
    results = of.read_all(fetcher, [FIRST, SECOND], NOW)
    assert "bot check" in results[0].problem and SECOND.feed_url not in hosts.urls


def test_robots_txt_that_disallows_the_feed_means_it_is_never_asked(fetcher_for):
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /feed/\n", headers={"content-type": "text/plain"})
    fetcher, hosts = fetcher_for({"https://www.example-news.com/robots.txt": robots, FIRST.feed_url: xml(rss(COUNCIL))})
    [result] = of.read_all(fetcher, [FIRST], NOW)
    assert result.stories == [] and "robots.txt" in result.problem
    assert hosts.urls == ["https://www.example-news.com/robots.txt"]


def test_a_page_that_is_not_a_feed_is_noted(fetcher_for):
    fetcher, _ = fetcher_for({FIRST.feed_url: httpx.Response(200, text="<html><p>hello")})
    assert of.read_all(fetcher, [FIRST], NOW)[0].problem == "not a feed"


@pytest.mark.parametrize(
    ("link", "url"),
    [
        ("https://www.example-news.com/a/?utm_medium=x&fbclid=1#top", "https://example-news.com/a"),
        ("https://example-news.com/story.php?id=42&utm_source=rss", "https://example-news.com/story.php?id=42"),
        ("mailto:news@example-news.com", None),
        ("javascript:alert(1)", None),
        ("https://patch.com/alabama/tuscaloosa/story", None),  # a competitor we never link to (#4962)
    ],
)
def test_story_links(link, url):
    assert of.story_url(link) == url


def test_a_date_far_in_the_future_is_not_believed():
    body = rss(("Zoning board meets", "https://example-news.com/z", "Sat, 03 Apr 2027 00:00:00 +0000")).encode()
    [story] = of.stories_in(FIRST, body, FIRST.feed_url, NOW)
    assert story.published_at is None


def test_a_dry_run_counts_per_outlet_and_never_opens_the_database(fetcher_for, monkeypatch):
    def no_database(*_a, **_k):
        raise AssertionError("a dry run opened the database")

    monkeypatch.setattr(of.store, "connect", no_database)
    fetcher, _ = fetcher_for({FIRST.feed_url: xml(rss(COUNCIL)), OTHER.feed_url: httpx.Response(500)})
    summary = of.run(feeds=[FIRST, OTHER], fetcher=fetcher, dry_run=True, now=NOW)
    assert (summary.feeds, summary.feeds_read, summary.stories, summary.new) == (2, 1, 1, None)
    assert summary.by_outlet == {"example-news": 1} and list(summary.problems) == ["other-main"]


def test_an_unknown_outlet_is_refused_before_any_request(monkeypatch):
    monkeypatch.setattr(of, "run", lambda **_: pytest.fail("ran"))
    assert of.main(["--outlet", "no-such-outlet", "--dry-run"]) == 2
