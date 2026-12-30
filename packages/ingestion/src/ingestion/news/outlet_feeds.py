"""Read local outlets' own RSS/Atom feeds into ``bronze.bronze_news_item`` (#5673).

    python -m ingestion.news.outlet_feeds --dry-run                     # read the feeds, write nothing
    python -m ingestion.news.outlet_feeds --outlet tuscaloosa-thread
    python -m ingestion.news.outlet_feeds

The feeds are the rows of ``dbt_project/seeds/local_news_feeds.csv`` that are switched on, passed their robots.txt
check and are plain feeds: a ``{term}`` row is a topic search for the data center finder, not the outlet's news, so it
is not read here. Every headline is kept with its link and date, as ``source = 'outlet_rss'`` and the seed's
``outlet_key``. No summary, body or byline is kept, and no article page is opened.

Politeness (AGENTS.md, "Scraping"): every request goes through ``PoliteFetcher``, which names ``open-navigator``, reads
the host's robots.txt first, and spaces requests per host; feeds are read one at a time. A 403, a 429 or a bot check
stops that host for the rest of the run, and nothing is retried.

Bronze keeps everything the feed lists. What a reader sees is filtered where it is served: ``place_local_news`` (the
local government word rule, the private-name gate, the content-safety words) and ``GET /api/news`` (the name gate
again). So this module logs counts only, never a headline.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

import httpx
from loguru import logger

from ingestion.data_centers.community_events import (
    PoliteFetcher,
    is_blocked_host,
    looks_like_bot_challenge,
)
from ingestion.data_centers.news_feeds import (
    LocalNewsFeed,
    parse_feed,
    parse_feed_datetime,
    read_feed_seed,
)
from ingestion.internet_archive.local_news import canonical_url, is_excluded_host
from ingestion.news import store

SOURCE = "outlet_rss"
MIN_INTERVAL = 3.0  # seconds between two requests to one host
STOP_STATUSES = (403, 429)
MAX_FEED_BYTES = 10 * 1024 * 1024  # a bigger answer is not a feed; it is not parsed
MAX_TITLE = 500
#: A story dated further ahead than this is a feed's mistake: it lands with no date (story_at = first seen).
FUTURE_SLACK = timedelta(days=1)
#: Query parameters that only say where a click came from; the story is the same without them.
_TRACKING = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid", "cmpid"})


@dataclass(frozen=True)
class Story:
    outlet_key: str
    outlet: str
    state_code: str
    feed_id: str
    feed_url: str
    url: str
    title: str
    published_at: datetime | None

    @property
    def news_item_id(self) -> str:
        return store.news_item_id(SOURCE, self.url)


@dataclass
class FeedResult:
    feed: LocalNewsFeed
    stories: list[Story] = field(default_factory=list)
    problem: str | None = None  # why it gave nothing (robots.txt, HTTP 403, not a feed, ...)


@dataclass
class RunSummary:
    feeds: int = 0
    feeds_read: int = 0
    stories: int = 0
    new: int | None = None  # None on a dry run: nothing was compared with the warehouse
    by_outlet: dict[str, int] = field(default_factory=dict)
    problems: dict[str, str] = field(default_factory=dict)  # feed_id -> why


def read_feeds(path: Path | None = None) -> list[LocalNewsFeed]:
    """The seed rows read every night: usable plain RSS/Atom feeds, each URL once, in seed order."""
    out: list[LocalNewsFeed] = []
    seen: set[str] = set()
    for feed in read_feed_seed(path):
        if feed.usable and not feed.is_template and feed.feed_url not in seen:
            seen.add(feed.feed_url)
            out.append(feed)
    return out


def story_url(link: str) -> str | None:
    """The story's link without its tracking parameters, else None when it isn't a web address we may link to.

    With no other parameter left it takes the form the Internet Archive loader stores (https, no ``www.``, no trailing
    slash), so one story found both ways is one ``news_item``.
    """
    try:
        parts = urlsplit(link.strip())
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    if is_blocked_host(link) or is_excluded_host(parts.hostname):
        return None
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not (k.lower().startswith("utm_") or k.lower() in _TRACKING)
    ]
    if not query and parts.path.strip("/"):
        return canonical_url(link.strip())
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def stories_in(feed: LocalNewsFeed, body: bytes, feed_url: str, now: datetime) -> list[Story]:
    """One Story per entry of the feed that has a headline and a link. Raises ``ElementTree.ParseError``."""
    out: list[Story] = []
    for entry in parse_feed(body):
        title = " ".join((entry["title"] or "").split())[:MAX_TITLE]
        url = story_url(urljoin(feed_url, entry["link"])) if entry["link"] else None
        if not title or not url:
            continue
        published = parse_feed_datetime(entry["published"])
        if published is not None and published > now + FUTURE_SLACK:
            published = None
        out.append(Story(feed.outlet_key, feed.outlet, feed.state_code, feed.feed_id, feed.feed_url, url, title,
                         published))
    return out


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def read_feed(fetcher: Any, feed: LocalNewsFeed, stopped: set[str], now: datetime) -> FeedResult:
    """Read one feed. ``stopped`` holds the hosts that refused us in this run; this adds to it."""
    result = FeedResult(feed)
    host = _host(feed.feed_url)
    if host in stopped:
        result.problem = "its host refused us earlier in this run"
        return result
    try:
        resp = fetcher.get(feed.feed_url)
    except PermissionError:
        result.problem = "robots.txt doesn't allow it, or couldn't be read"
        return result
    except httpx.HTTPError as err:
        result.problem = f"no answer ({type(err).__name__})"
        return result
    answered = {host, _host(str(resp.url)) or host}  # a redirect may land on another host
    if resp.status_code in STOP_STATUSES:
        stopped.update(answered)
        result.problem = f"HTTP {resp.status_code}: that host is not asked again this run"
        return result
    if resp.status_code != 200:
        result.problem = f"HTTP {resp.status_code}"
        return result
    if len(resp.content) > MAX_FEED_BYTES:
        result.problem = "the answer is too big to be a feed"
        return result
    try:
        result.stories = stories_in(feed, resp.content, str(resp.url), now)
    except (ElementTree.ParseError, ValueError):
        result.problem = "not a feed"
    # Only a page with no story in it is checked: a feed's own headline may well say "captcha".
    if not result.stories and looks_like_bot_challenge(resp.text):
        stopped.update(answered)
        result.problem = "a bot check: that host is not asked again this run"
    return result


def read_all(fetcher: Any, feeds: Iterable[LocalNewsFeed], now: datetime) -> list[FeedResult]:
    """Every feed, one request at a time; a host that refuses is skipped from then on."""
    stopped: set[str] = set()
    results = []
    for feed in feeds:
        res = read_feed(fetcher, feed, stopped, now)
        results.append(res)
        if res.problem:
            logger.warning("{}: {}", feed.feed_id, res.problem)
        else:
            logger.info("{}: {} headlines", feed.feed_id, len(res.stories))
    return results


def unique_stories(results: Iterable[FeedResult]) -> list[Story]:
    """One Story per link: a story in two of an outlet's feeds is kept once (the first feed's)."""
    seen: dict[str, Story] = {}
    for res in results:
        for story in res.stories:
            seen.setdefault(story.url, story)
    return list(seen.values())


def item_rows(stories: Iterable[Story]) -> list[tuple[Any, ...]]:
    """``store.ITEM_COLUMNS`` rows: headline, link and date. Snippet, audio and transcript stay empty."""
    from psycopg2.extras import Json

    return [
        (s.news_item_id, SOURCE, "article", s.outlet_key or None, s.url, s.title, s.outlet or None, s.published_at,
         None, None, None, None, Json({"feed_id": s.feed_id, "feed_url": s.feed_url, "state_code": s.state_code}))
        for s in stories
    ]


def land(conn: Any, stories: list[Story]) -> int:
    """Upsert the stories and commit; returns how many we did not hold before. Nothing is deleted or blanked."""
    store.create_tables(conn)
    if not stories:
        return 0
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT news_item_id FROM {store.ITEM_TABLE} WHERE news_item_id = ANY(%s)",
            ([s.news_item_id for s in stories],),
        )
        held = {r[0] for r in cur.fetchall()}
    store.upsert_items(conn, item_rows(stories))
    conn.commit()
    return sum(s.news_item_id not in held for s in stories)


def run(
    *,
    feeds: list[LocalNewsFeed],
    fetcher: Any = None,
    dsn: str | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
) -> RunSummary:
    """Read ``feeds`` and, unless ``dry_run``, land their headlines. Returns the counts."""
    fetcher = fetcher or PoliteFetcher(min_interval=MIN_INTERVAL)
    results = read_all(fetcher, feeds, now or datetime.now(UTC))
    stories = unique_stories(results)
    summary = RunSummary(
        feeds=len(results),
        feeds_read=sum(r.problem is None for r in results),
        stories=len(stories),
        problems={r.feed.feed_id: r.problem for r in results if r.problem},
    )
    for story in stories:
        summary.by_outlet[story.outlet_key] = summary.by_outlet.get(story.outlet_key, 0) + 1
    if dry_run:
        return summary
    conn = store.connect(dsn)
    try:
        summary.new = land(conn, stories)
    finally:
        conn.close()
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.news.outlet_feeds",
        description="Read local outlets' own RSS/Atom feeds: headlines, links and dates (#5673).",
    )
    parser.add_argument("--outlet", default=None, help="Only this outlet_key.")
    parser.add_argument("--dry-run", action="store_true", help="Read and count per outlet; write nothing.")
    parser.add_argument("--feed-seed", type=Path, default=None, help="Default dbt_project/seeds/local_news_feeds.csv.")
    parser.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse).")
    args = parser.parse_args(argv)

    feeds = read_feeds(args.feed_seed)
    if args.outlet:
        feeds = [f for f in feeds if f.outlet_key == args.outlet]
        if not feeds:
            logger.error("No switched-on feed has the outlet_key {!r}", args.outlet)
            return 2
    summary = run(feeds=feeds, dsn=args.dsn, dry_run=args.dry_run)
    for outlet_key, count in sorted(summary.by_outlet.items()):
        logger.info("{}: {} headlines", outlet_key, count)
    if args.dry_run:
        logger.success("Dry run: {} of {} feeds read, {} headlines would land", summary.feeds_read, summary.feeds,
                       summary.stories)
    else:
        logger.success("Landed {} headlines ({} new) from {} of {} feeds", summary.stories, summary.new,
                       summary.feeds_read, summary.feeds)
    return 0 if summary.feeds_read else 1


if __name__ == "__main__":
    raise SystemExit(main())
