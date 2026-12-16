"""Land headlines from local outlets' own news sitemaps into ``bronze.bronze_news_item`` (#1683).

    python -m ingestion.news.sitemaps --dry-run                 # per outlet: entries with a news:title, and kept
    python -m ingestion.news.sitemaps --outlet abc-33-40 --dry-run
    python -m ingestion.news.sitemaps --max-outlets 5           # land what the keep rule keeps

Outlets come from the seed ``dbt_project/seeds/news_outlet.csv``; an outlet is read when it has a
``website_url`` and at least one enabled feed in ``local_news_feeds.csv``. For each, the loader reads
the host's robots.txt, follows its ``Sitemap:`` lines (news sitemaps first, at most ``MAX_SITEMAPS``)
and one level of sitemap index (at most ``MAX_INDEX_CHILDREN`` children, news ones first), and parses
the Google News sitemap entries (``news:title``, ``news:publication_date``, ``news:language``,
``news:keywords``). A news sitemap lists an outlet's last two days, so a nightly run keeps up.

Politeness (AGENTS.md, "Scraping"): every request goes through ``PoliteFetcher``, which names
``open-navigator``, honours robots.txt (and its Crawl-delay) for every sitemap URL, on any host, and
spaces requests per host. A 403 or 429 stops that host for the rest of the run; nothing is retried.

An entry is kept when its title says a keyword of a curated topic (``curated_topics.csv``) as a whole
word, the same rule as the GDELT loader. Kept entries land with ``source = 'news_sitemap'``,
``outlet_key`` set, ``published_at`` from ``news:publication_date`` (a time with no zone is read as
UTC; a bare date is kept as that day at 00:00 UTC), and ``raw`` = ``sitemap_url``, ``news_keywords``
and ``topic_query_ids``. Only the outlet's own headline, URL and date are read: no article text.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx
from loguru import logger

from ingestion.news import gdelt_gkg, store

SOURCE = "news_sitemap"
OUTLET_SEED = "news_outlet.csv"
FEED_SEED = "local_news_feeds.csv"
MAX_SITEMAPS = 5         # Sitemap: lines read per outlet (news ones first)
MAX_INDEX_CHILDREN = 5   # children of a sitemap index read (news ones first); an index inside an index is not followed
RAW_KEYS = ("sitemap_url", "news_keywords", "topic_query_ids")
STOP_STATUSES = (403, 429)
MAX_SITEMAP_BYTES = 50 * 1024 * 1024  # the sitemap protocol's limit, uncompressed; a bigger one is not parsed


@dataclass(frozen=True)
class Outlet:
    outlet_key: str
    outlet_name: str
    website_url: str
    state_code: str


@dataclass
class Entry:
    """One ``<url>`` of a news sitemap that carries a ``news:title``."""

    url: str
    title: str
    published_at: datetime | None
    language: str | None
    keywords: list[str]
    sitemap_url: str
    query_ids: list[str] = field(default_factory=list)


@dataclass
class Parsed:
    """A parsed sitemap: an index (``children``) or a URL set (``entries`` with a news:title, out of ``urls``)."""

    kind: str  # "index", "urlset" or "unknown"
    children: list[str] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list)
    urls: int = 0


@dataclass
class OutletResult:
    outlet: Outlet
    sitemaps: list[str] = field(default_factory=list)  # sitemap URLs read (fetched and parsed)
    entries: list[Entry] = field(default_factory=list)  # entries with a news:title
    stopped: str | None = None  # why the host was stopped (403 / 429), when it was

    def kept(self) -> list[Entry]:
        return [e for e in self.entries if e.query_ids]


# --- seeds -----------------------------------------------------------------------------------


def _seed_dir() -> Path:
    from core_lib.paths import repo_root

    return repo_root(__file__) / "dbt_project" / "seeds"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in ("true", "t", "1", "yes", "y")


def read_outlets(outlet_seed: Path | None = None, feed_seed: Path | None = None) -> list[Outlet]:
    """Outlets with a ``website_url`` and at least one enabled feed, in seed order."""
    with (feed_seed or _seed_dir() / FEED_SEED).open(newline="", encoding="utf-8") as fh:
        enabled = {
            (r.get("outlet_key") or "").strip()
            for r in csv.DictReader(fh)
            if _truthy(r.get("enabled") or "true")
        }
    out = []
    with (outlet_seed or _seed_dir() / OUTLET_SEED).open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            key = (r.get("outlet_key") or "").strip()
            site = (r.get("website_url") or "").strip().rstrip("/")
            if key and site and key in enabled:
                out.append(Outlet(key, (r.get("outlet_name") or "").strip(), site,
                                  (r.get("state_code") or "").strip().upper()))
    return out


# --- parsing -----------------------------------------------------------------------------------


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child(el: ElementTree.Element, name: str) -> ElementTree.Element | None:
    return next((c for c in el if _local(c.tag) == name), None)


def _text(el: ElementTree.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def parse_datetime(value: str) -> datetime | None:
    """A W3C datetime (``2026-12-03T14:05:00-06:00``, ``...Z``, or a bare ``2026-12-03``) as an aware UTC datetime."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            d = date.fromisoformat(value)
            return datetime(d.year, d.month, d.day, tzinfo=UTC)
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(UTC)


def parse_sitemap(body: str | bytes, sitemap_url: str) -> Parsed:
    """Parse a sitemap index or a URL set. Only ``<url>`` entries with a ``news:title`` become entries."""
    try:
        root = ElementTree.fromstring(body)
    except ElementTree.ParseError as err:
        logger.warning("{}: not XML ({})", sitemap_url, err)
        return Parsed("unknown")
    kind = _local(root.tag)
    if kind == "sitemapindex":
        locs = [_text(_child(sm, "loc")) for sm in root if _local(sm.tag) == "sitemap"]
        return Parsed("index", children=[u for u in locs if u])
    if kind != "urlset":
        return Parsed("unknown")
    parsed = Parsed("urlset")
    for u in root:
        if _local(u.tag) != "url":
            continue
        parsed.urls += 1
        loc = _text(_child(u, "loc"))
        news = _child(u, "news")
        title = " ".join(_text(_child(news, "title")).split()) if news is not None else ""
        if not loc or not title:
            continue
        publication = _child(news, "publication")
        keywords = [k.strip() for k in _text(_child(news, "keywords")).split(",") if k.strip()]
        parsed.entries.append(Entry(
            url=loc,
            title=title,
            published_at=parse_datetime(_text(_child(news, "publication_date"))),
            language=_text(_child(publication, "language")) or None if publication is not None else None,
            keywords=keywords,
            sitemap_url=sitemap_url,
        ))
    return parsed


def news_first(urls: Iterable[str], limit: int) -> list[str]:
    """Unique URLs, those with "news" in their path first (stable), at most ``limit``."""
    seen: list[str] = []
    for u in urls:
        if u and u not in seen:
            seen.append(u)
    return sorted(seen, key=lambda u: "news" not in urlsplit(u).path.lower())[:limit]


def mark_topics(entries: Iterable[Entry], patterns: dict[str, re.Pattern[str]]) -> None:
    """Set each entry's ``query_ids``: the curated topics whose keyword its title says as a whole word."""
    for e in entries:
        e.query_ids = sorted(qid for qid, pat in patterns.items() if pat.search(e.title))


# --- fetching ----------------------------------------------------------------------------------


class HostStopped(RuntimeError):
    """A 403 or 429: the host is not asked again this run."""


def _body(resp: httpx.Response, url: str) -> bytes:
    data = resp.content
    if url.lower().endswith(".gz") or data[:2] == b"\x1f\x8b":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                data = gz.read(MAX_SITEMAP_BYTES + 1)  # never inflate past the protocol limit
        except OSError:
            pass
    return data


def fetch_sitemap(fetcher: Any, url: str, stopped: set[str]) -> Parsed | None:
    """Fetch and parse one sitemap; None when robots.txt disallows it or it errs. Raises ``HostStopped`` on 403/429."""
    host = (urlsplit(url).hostname or "").lower()
    if host in stopped:
        return None
    try:
        resp = fetcher.get(url)
    except PermissionError as err:
        logger.info("{}: {}", url, err)
        return None
    except httpx.HTTPError as err:
        logger.warning("{}: {}", url, err)
        return None
    if resp.status_code in STOP_STATUSES:
        stopped.add(host)
        raise HostStopped(f"{host} answered {resp.status_code}")
    if resp.status_code != 200:
        logger.info("{}: HTTP {}", url, resp.status_code)
        return None
    body = _body(resp, url)
    if len(body) > MAX_SITEMAP_BYTES:
        logger.warning("{}: over {:,} bytes; not parsed", url, MAX_SITEMAP_BYTES)
        return None
    return parse_sitemap(body, url)


def read_outlet(fetcher: Any, outlet: Outlet, patterns: dict[str, re.Pattern[str]],
                stopped: set[str] | None = None) -> OutletResult:
    """Read one outlet's news sitemaps (robots.txt ``Sitemap:`` lines, then one level of index)."""
    stopped = stopped if stopped is not None else set()
    result = OutletResult(outlet)
    home = outlet.website_url + "/"
    if (urlsplit(home).hostname or "").lower() in stopped:
        result.stopped = "host stopped earlier in this run"
        return result
    try:
        for sm_url in news_first(fetcher.sitemaps(home), MAX_SITEMAPS):
            parsed = fetch_sitemap(fetcher, sm_url, stopped)
            if parsed is None:
                continue
            result.sitemaps.append(sm_url)
            result.entries += parsed.entries
            if parsed.kind == "index":
                for child_url in news_first(parsed.children, MAX_INDEX_CHILDREN):
                    child = fetch_sitemap(fetcher, child_url, stopped)
                    if child is None:
                        continue
                    result.sitemaps.append(child_url)
                    result.entries += child.entries  # an index inside an index is not followed
    except HostStopped as err:
        result.stopped = str(err)
        logger.warning("{}: {}; stopping that host for this run", outlet.outlet_key, err)
    mark_topics(result.entries, patterns)
    return result


# --- landing ----------------------------------------------------------------------------------


def raw_for(entry: Entry) -> dict[str, Any]:
    """The ``raw`` jsonb: named fields only (see RAW_KEYS)."""
    return {"sitemap_url": entry.sitemap_url, "news_keywords": entry.keywords, "topic_query_ids": entry.query_ids}


def item_rows(results: Iterable[OutletResult]) -> list[tuple[Any, ...]]:
    """Kept entries as ``store.ITEM_COLUMNS`` rows, one per URL (topics merged when a URL is in two sitemaps)."""
    from psycopg2.extras import Json

    merged: dict[str, tuple[OutletResult, Entry]] = {}
    for res in results:
        for e in res.kept():
            iid = store.news_item_id(SOURCE, e.url)
            if iid in merged:
                merged[iid][1].query_ids = sorted(set(merged[iid][1].query_ids) | set(e.query_ids))
            else:
                merged[iid] = (res, e)
    return [
        (iid, SOURCE, "article", res.outlet.outlet_key, e.url, e.title, res.outlet.outlet_name or None,
         e.published_at, None, e.language, None, None, Json(raw_for(e)))
        for iid, (res, e) in merged.items()
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Land headlines from local outlets' news sitemaps (#1683).")
    parser.add_argument("--dry-run", action="store_true", help="Read and report per outlet; write nothing.")
    parser.add_argument("--outlet", default=None, help="Only this outlet_key.")
    parser.add_argument("--max-outlets", type=int, default=0, help="Read at most N outlets (0 = all).")
    parser.add_argument("--outlet-seed", type=Path, default=None, help=f"Default dbt_project/seeds/{OUTLET_SEED}.")
    parser.add_argument("--feed-seed", type=Path, default=None, help=f"Default dbt_project/seeds/{FEED_SEED}.")
    parser.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse).")
    args = parser.parse_args(argv)

    outlets = read_outlets(args.outlet_seed, args.feed_seed)
    if args.outlet:
        outlets = [o for o in outlets if o.outlet_key == args.outlet]
        if not outlets:
            logger.error("No enabled outlet with a website_url is keyed {!r}", args.outlet)
            return 2
    if args.max_outlets > 0:
        outlets = outlets[: args.max_outlets]
    patterns = gdelt_gkg.keyword_regex(gdelt_gkg.load_topics())

    from ingestion.data_centers.community_events import PoliteFetcher

    fetcher = PoliteFetcher(min_interval=3.0)
    stopped: set[str] = set()
    results = []
    for outlet in outlets:
        res = read_outlet(fetcher, outlet, patterns, stopped)
        results.append(res)
        logger.info("{} ({}): {} sitemaps, {} entries with a news:title, {} kept{}", outlet.outlet_key,
                    outlet.state_code, len(res.sitemaps), len(res.entries), len(res.kept()),
                    f"; stopped: {res.stopped}" if res.stopped else "")
    rows = item_rows(results)
    if args.dry_run:
        logger.success("Dry run: {} outlets, {} entries with a news:title, {} items would land", len(results),
                       sum(len(r.entries) for r in results), len(rows))
        return 0
    conn = store.connect(args.dsn)
    try:
        store.create_tables(conn)
        n = store.upsert_items(conn, rows)
        conn.commit()
    finally:
        conn.close()
    logger.success("Landed {} news sitemap items from {} outlets", n, len(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
