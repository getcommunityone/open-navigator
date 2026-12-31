"""Add one news story or video to one town, by hand (#5796).

    python -m ingestion.news.add_place_story --jurisdiction-id mountain_brook_0151696 \\
        --url "https://www.youtube.com/watch?v=iiHbWNFFQmI" --publisher "CBS 42"            # shows it, saves nothing
    python -m ingestion.news.add_place_story ... --apply                                    # saves it

For a story a person found that no feed of ours carries, such as a TV station's report on one town. One link a call: no
list, no crawl. The headline, the publisher and the date are read from the page itself; a page that doesn't say its
headline or date is refused rather than guessed. ``--publisher`` only replaces the name shown.

* A YouTube link is asked only through the VPN guard (``scrapers.youtube.vpn_guard``), never from the home line.
* Any other page goes through ``PoliteFetcher``: it names ``open-navigator`` and reads robots.txt first. A 403, a 429
  or a bot check means stop.

It lands in ``bronze.bronze_news_item`` as ``source = 'place_pick'`` with the town in ``raw.jurisdiction_id``. No article
text, description or byline is kept. ``place_local_news`` shows it after the same private-name gate and content-safety
words as every other story, so a story added here can still be left out.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

from ingestion.data_centers.community_events import (
    PoliteFetcher,
    looks_like_bot_challenge,
)
from ingestion.news import store
from ingestion.news.links import youtube_video_id
from ingestion.news.outlet_feeds import FUTURE_SLACK, MAX_TITLE, story_url

SOURCE = "place_pick"
OEMBED_URL = "https://www.youtube.com/oembed"
YOUTUBE_PAUSE = 2.0  # seconds between the two requests one video takes

_META = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_JSON_DATE = re.compile(r'"(?:datePublished|uploadDate)"\s*:\s*"([^"]+)"')


class StoryError(ValueError):
    """The page can't be added; the message says why."""


@dataclass(frozen=True)
class PlaceStory:
    jurisdiction_id: str
    state_code: str
    url: str
    title: str
    publisher: str
    published_at: datetime
    media_type: str

    @property
    def news_item_id(self) -> str:
        # The town is part of the id, so one story can be added to two towns.
        return store.news_item_id(f"{SOURCE}:{self.jurisdiction_id}", self.url)


@dataclass(frozen=True)
class PageFacts:
    title: str | None
    publisher: str | None
    published_at: datetime | None


def _metas(page: str) -> dict[str, str]:
    """The page's ``<meta>`` values by property, name or itemprop; the first of each wins."""
    out: dict[str, str] = {}
    for tag in _META.findall(page):
        attrs = {k.lower(): html.unescape(a or b) for k, a, b in _ATTR.findall(tag)}
        key = attrs.get("property") or attrs.get("name") or attrs.get("itemprop")
        value = " ".join((attrs.get("content") or "").split())
        if key and value:
            out.setdefault(key.lower(), value)
    return out


def parse_when(value: str | None) -> datetime | None:
    """An ISO 8601 date or time as an aware datetime (UTC when it has no zone), else None."""
    try:
        when = datetime.fromisoformat((value or "").strip())
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def page_facts(page: str) -> PageFacts:
    """The headline, publisher and date a page states about itself."""
    metas = _metas(page)
    stated = metas.get("article:published_time") or metas.get("datepublished") or metas.get("uploaddate")
    if not stated and (m := _JSON_DATE.search(page)):
        stated = m.group(1)
    return PageFacts(metas.get("og:title"), metas.get("og:site_name"), parse_when(stated))


def _check(status: int, body: str, what: str) -> None:
    if status in (403, 429):
        raise StoryError(f"{what} refused us (HTTP {status}): stop here, don't ask again")
    if status != 200:
        raise StoryError(f"{what} answered HTTP {status}")
    if looks_like_bot_challenge(body):
        raise StoryError(f"{what} answered with a bot check: stop here")


def read_youtube(
    video_id: str, *, client: Any = None, guard: Callable[[], Any] | None = None, sleep: Callable[[float], None] = time.sleep
) -> tuple[str, PageFacts]:
    """The video's link and facts. ``guard`` must pass before the first request (default: the VPN guard)."""
    if guard is None:
        from scrapers.youtube.vpn_guard import require_vpn as guard
    guard()
    client = client or httpx.Client(timeout=30.0, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    url = f"https://www.youtube.com/watch?v={video_id}"
    card = client.get(OEMBED_URL, params={"url": url, "format": "json"})
    _check(card.status_code, "", "YouTube")
    try:
        data = json.loads(card.text)
    except ValueError as err:
        raise StoryError("YouTube's answer about the video could not be read") from err
    sleep(YOUTUBE_PAUSE)
    guard()
    page = client.get(url)
    _check(page.status_code, "", "YouTube")
    return url, PageFacts(data.get("title"), data.get("author_name"), page_facts(page.text).published_at)


def read_article(url: str, *, fetcher: Any = None) -> tuple[str, PageFacts]:
    clean = story_url(url)
    if clean is None:
        raise StoryError("that is not a link we may show")
    fetcher = fetcher or PoliteFetcher()
    try:
        resp = fetcher.get(url)
    except PermissionError as err:
        raise StoryError("the site's robots.txt doesn't allow it, or couldn't be read") from err
    except httpx.HTTPError as err:
        raise StoryError(f"the site gave no answer ({type(err).__name__})") from err
    _check(resp.status_code, resp.text, "the site")
    return clean, page_facts(resp.text)


def build_story(
    jurisdiction_id: str, state_code: str, url: str, facts: PageFacts, *, publisher: str | None, media_type: str, now: datetime
) -> PlaceStory:
    """The story to save. Raises when the page doesn't say its headline, publisher or date."""
    title = " ".join((facts.title or "").split())[:MAX_TITLE]
    name = " ".join((publisher or facts.publisher or "").split())
    if not title:
        raise StoryError("the page doesn't say its headline")
    if not name:
        raise StoryError("the page doesn't say who published it: give --publisher")
    if facts.published_at is None:
        raise StoryError("the page doesn't say when it was published")
    if facts.published_at > now + FUTURE_SLACK:
        raise StoryError("the page's date is in the future")
    return PlaceStory(jurisdiction_id, state_code, url, title, name, facts.published_at, media_type)


def read_story(jurisdiction_id: str, state_code: str, url: str, *, publisher: str | None = None) -> PlaceStory:
    video_id = youtube_video_id(url)
    link, facts = read_youtube(video_id) if video_id else read_article(url)
    return build_story(jurisdiction_id, state_code, link, facts, publisher=publisher,
                       media_type="video" if video_id else "article", now=datetime.now(UTC))


def item_row(story: PlaceStory) -> tuple[Any, ...]:
    """One ``store.ITEM_COLUMNS`` row; snippet, audio and transcript stay empty."""
    from psycopg2.extras import Json

    return (story.news_item_id, SOURCE, story.media_type, None, story.url, story.title, story.publisher,
            story.published_at, None, None, None, None,
            Json({"jurisdiction_id": story.jurisdiction_id, "state_code": story.state_code}))


def place_state(conn: Any, jurisdiction_id: str) -> str | None:
    with conn.cursor() as cur:
        cur.execute("SELECT state_code FROM public.jurisdictions WHERE jurisdiction_id = %s", (jurisdiction_id,))
        row = cur.fetchone()
    return row[0] if row else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ingestion.news.add_place_story",
                                     description="Add one news story or video to one town (#5796).")
    parser.add_argument("--jurisdiction-id", required=True)
    parser.add_argument("--url", required=True, help="The story's page, or a YouTube video.")
    parser.add_argument("--publisher", default=None, help="The name to show, when the page's own isn't clear.")
    parser.add_argument("--apply", action="store_true", help="Save it. Without this, only show what would be saved.")
    parser.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse).")
    args = parser.parse_args(argv)

    conn = store.connect(args.dsn)
    try:
        state_code = place_state(conn, args.jurisdiction_id)
        if state_code is None:
            logger.error("No place has the id {!r}", args.jurisdiction_id)
            return 2
        try:
            story = read_story(args.jurisdiction_id, state_code, args.url, publisher=args.publisher)
        except StoryError as err:
            logger.error("Not added: {}", err)
            return 1
        logger.info("{} | {} | {} | {}", story.title, story.publisher, story.published_at.date(), story.url)
        if not args.apply:
            logger.success("Dry run: nothing saved. Add --apply to save it.")
            return 0
        store.create_tables(conn)
        store.upsert_items(conn, [item_row(story)])
        conn.commit()
        logger.success("Saved. The town's page shows it after the next build of place_local_news, if it passes the gates.")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
