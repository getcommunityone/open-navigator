"""Land news items from GDELT's bulk GKG files into ``bronze.bronze_news_item`` (#1672).

    python -m ingestion.news.gdelt_gkg --resume             # every file not landed yet (the nightly run)
    python -m ingestion.news.gdelt_gkg --last 4 --dry-run
    python -m ingestion.news.gdelt_gkg --since 20261204000000 --max-files 8
    python -m ingestion.news.gdelt_gkg --last 96            # land the last day

GDELT writes a GKG 2.1 file every 15 minutes under https://data.gdeltproject.org/gdeltv2/.
It lists a file before the file can be fetched: for up to an hour the newest ones answer 404
(#1682). Every run therefore stops ``--lag-files`` files (default 4, one hour) behind the
newest listed. Each zip is streamed in memory and never written to disk. A row is kept only when its page
title or URL says a keyword of a curated topic (``dbt_project/seeds/curated_topics.csv``) as
a whole word AND it is likely a US story: it names a US place, or it names no place at all
and its host is not under a foreign country domain. A row that names only foreign places is
dropped. (GDELT finds no place in many local stories: in the file probed for #1672, 6 of the
14 US stories that matched a topic named none, a city council vote among them. dbt reads the
place from the title later.) ``raw`` holds a fixed list of named fields; no person names,
quotations, tone or theme scores are read or stored. The dates GDELT gives are when it *saw*
the page, so ``published_at`` is set only from the page's own precise timestamp, read as UTC.
The seen time goes in ``raw.gdelt_seen_at``.
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import re
import time
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from loguru import logger

from ingestion.news import links, store

BASE_URL = "https://data.gdeltproject.org/gdeltv2/"  # http answers 301 to here (#1682)
LASTUPDATE_URL = BASE_URL + "lastupdate.txt"
SOURCE = "gdelt_gkg"
SEED_NAME = "curated_topics.csv"
STEP = timedelta(minutes=15)
DEFAULT_LAG_FILES = 4    # one hour: a listed file can answer 404 that long
RESUME_LOOKBACK = 96     # one day: how far before the newest landed file a resume looks for unread files
RESUME_MAX_FILES = 384   # four days: the most one resume run reads unless --max-files says otherwise
FILE_RE = re.compile(r"(\d{14})\.gkg\.csv\.zip")
N_COLUMNS = 27
RAW_KEYS = ("gkg_record_id", "source_name", "gdelt_seen_at", "places", "organizations",
            "topic_query_ids", "file_name")

# GKG 2.1 column indexes used here (everything else is ignored)
C_RECORD, C_DATE, C_SOURCE, C_URL, C_LOCATIONS, C_ORGS, C_EMBEDS, C_EXTRAS = 0, 1, 3, 4, 10, 14, 21, 26

# Two-letter domains that US outlets use as ordinary names; any other two-letter ending is a foreign country's.
_GENERIC_TWO_LETTER = frozenset({"us", "tv", "co", "io", "fm", "me", "ai", "ly", "to", "cc", "ws", "gg", "la", "am"})

_TITLE_RE = re.compile(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", re.DOTALL)
_PUBLISHED_RE = re.compile(r"<PAGE_PRECISEPUBTIMESTAMP>(\d{14})</PAGE_PRECISEPUBTIMESTAMP>")


@dataclass(frozen=True)
class Topic:
    query_id: str
    keywords: tuple[str, ...]


@dataclass
class GkgRow:
    record_id: str
    seen_at: datetime | None
    source_name: str
    url: str
    title: str
    published_at: datetime | None
    places: list[dict[str, str]]
    organizations: list[str]
    embeds: list[str] = field(default_factory=list)
    names_any_place: bool = False  # GDELT found a place of any country (``places`` holds only the US ones)


@dataclass
class KeptItem:
    row: GkgRow
    query_ids: list[str]


# --- topics ------------------------------------------------------------------------------

def default_seed_path() -> Path:
    """``dbt_project/seeds/curated_topics.csv`` of the repository this module lives in."""
    from core_lib.paths import repo_root

    return repo_root(__file__) / "dbt_project" / "seeds" / SEED_NAME


def load_topics(path: Path | None = None) -> list[Topic]:
    """Topics with at least one keyword from the curated seed (``|``-separated keywords)."""
    with (path or default_seed_path()).open(newline="", encoding="utf-8") as fh:
        topics = []
        for rec in csv.DictReader(fh):
            words = tuple(w.strip() for w in (rec.get("keywords") or "").split("|") if w.strip())
            if words and (rec.get("query_id") or "").strip():
                topics.append(Topic(rec["query_id"].strip(), words))
    return topics


def keyword_regex(topics: Iterable[Topic]) -> dict[str, re.Pattern[str]]:
    """One whole-word, case-insensitive pattern per topic ``query_id``."""
    out: dict[str, re.Pattern[str]] = {}
    for t in topics:
        alts = "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in sorted(t.keywords, key=len, reverse=True))
        out[t.query_id] = re.compile(rf"(?<!\w)(?:{alts})(?!\w)", re.IGNORECASE)
    return out


# --- parsing -----------------------------------------------------------------------------

def _parse_ts(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    except ValueError:
        return None


def parse_places(field_value: str) -> list[dict[str, str]]:
    """US places from a V2 enhanced locations field, deduplicated by (type, name, feature id)."""
    seen: set[tuple[str, str, str]] = set()
    places: list[dict[str, str]] = []
    for entry in (field_value or "").split(";"):
        bits = entry.split("#")
        if len(bits) < 8 or bits[2] != "US":
            continue
        key = (bits[0], bits[1], bits[7])
        if key in seen:
            continue
        seen.add(key)
        places.append({"type": bits[0], "name": bits[1], "adm1": bits[3], "adm2": bits[4],
                       "feature_id": bits[7]})
    return places


def parse_organizations(field_value: str) -> list[str]:
    """Organization names from ``name,offset`` entries, deduplicated in order."""
    names: list[str] = []
    for entry in (field_value or "").split(";"):
        name = entry.rsplit(",", 1)[0].strip() if "," in entry else entry.strip()
        if name and name not in names:
            names.append(name)
    return names


def clean_embeds(field_value: str) -> list[str]:
    """Video embed URLs from the ``;``-separated field, minus the quote debris GDELT leaves on some."""
    urls: list[str] = []
    for e in (field_value or "").split(";"):
        e = re.sub(r"""(&quot|&#39|[\\"'])+$""", "", e.strip())
        if e.startswith(("http://", "https://")) and e not in urls:
            urls.append(e)
    return urls


def parse_row(cells: list[str]) -> GkgRow | None:
    """A ``GkgRow`` from the 27 tab-split cells, or None for a short row or a non-http(s) URL."""
    if len(cells) != N_COLUMNS:
        return None
    url = cells[C_URL].strip()
    if urlsplit(url).scheme not in ("http", "https"):
        return None
    extras = cells[C_EXTRAS]
    m = _TITLE_RE.search(extras)
    title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
    pub = _PUBLISHED_RE.search(extras)
    return GkgRow(
        record_id=cells[C_RECORD],
        seen_at=_parse_ts(cells[C_DATE]),
        source_name=cells[C_SOURCE],
        url=url,
        title=title,
        published_at=_parse_ts(pub.group(1)) if pub else None,
        places=parse_places(cells[C_LOCATIONS]),
        organizations=parse_organizations(cells[C_ORGS]),
        embeds=clean_embeds(cells[C_EMBEDS]),
        names_any_place=any(e.count("#") >= 7 for e in cells[C_LOCATIONS].split(";")),
    )


def foreign_host(url: str) -> bool:
    """True when the URL's host ends in another country's two-letter domain (``.au``, ``.co.uk``)."""
    ending = (urlsplit(url).hostname or "").lower().rsplit(".", 1)[-1]
    return len(ending) == 2 and ending not in _GENERIC_TWO_LETTER


def url_words(url: str) -> str:
    """The URL's host and path with ``-`` and ``_`` read as spaces (for whole-word matching)."""
    parts = urlsplit(url)
    return re.sub(r"[-_/.]+", " ", f"{parts.netloc} {parts.path}")


def matched_topics(row: GkgRow, patterns: dict[str, re.Pattern[str]]) -> list[str]:
    text = f"{row.title}\n{url_words(row.url)}"
    return sorted(qid for qid, pat in patterns.items() if pat.search(text))


def keep(row: GkgRow, patterns: dict[str, re.Pattern[str]]) -> KeptItem | None:
    """The row with its matched topic ids when it says a topic keyword and is likely a US story.

    Likely US: it names a US place, or it names no place at all and its host is not foreign.
    """
    if not row.places and (row.names_any_place or foreign_host(row.url)):
        return None
    ids = matched_topics(row, patterns)
    return KeptItem(row, ids) if ids else None


def raw_for(item: KeptItem, file_name: str) -> dict[str, Any]:
    """The ``raw`` jsonb: named fields only (see RAW_KEYS)."""
    row = item.row
    return {
        "gkg_record_id": row.record_id,
        "source_name": row.source_name,
        "gdelt_seen_at": row.seen_at.isoformat() if row.seen_at else None,
        "places": row.places,
        "organizations": row.organizations,
        "topic_query_ids": item.query_ids,
        "file_name": file_name,
    }


def parse_text(text: str, patterns: dict[str, re.Pattern[str]]) -> tuple[int, list[KeptItem]]:
    """``(rows_seen, kept)`` for the text of one GKG file.

    Rows end in ``\\n`` only. ``str.splitlines`` would also cut at U+2028, U+0085 and other separators that
    can sit inside a page title, and the row would be lost as two short ones.
    """
    seen = 0
    kept: list[KeptItem] = []
    for line in text.split("\n"):
        line = line.rstrip("\r")
        if not line:
            continue
        seen += 1
        row = parse_row(line.split("\t"))
        if row is None:
            continue
        item = keep(row, patterns)
        if item:
            kept.append(item)
    return seen, kept


# --- files -------------------------------------------------------------------------------

def file_name_for(ts: datetime) -> str:
    return f"{ts:%Y%m%d%H%M%S}.gkg.csv.zip"


def newest_from_lastupdate(text: str) -> datetime:
    for line in text.splitlines():
        m = FILE_RE.search(line)
        if m:
            ts = _parse_ts(m.group(1))
            if ts:
                return ts
    raise ValueError("no .gkg.csv.zip entry in lastupdate.txt")


def last_file_names(newest: datetime, count: int) -> list[str]:
    """The newest ``count`` file names, oldest first, stepping back 15 minutes."""
    return [file_name_for(newest - STEP * i) for i in range(count - 1, -1, -1)]


def since_file_names(since: datetime, newest: datetime) -> list[str]:
    """Every 15-minute file from ``since`` (rounded up to the next quarter hour) to ``newest``."""
    start = since.replace(second=0, microsecond=0)
    if start.minute % 15 or since.second or since.microsecond:
        start = start.replace(minute=start.minute - start.minute % 15) + STEP
    names = []
    while start <= newest:
        names.append(file_name_for(start))
        start += STEP
    return names


def resume_file_names(landed: Iterable[str], newest: datetime, *, lookback: int = RESUME_LOOKBACK) -> list[str]:
    """Every file not landed yet, oldest first, up to ``newest``.

    It starts ``lookback`` files before the newest landed one, not just after it: a file a past run could not
    read (a 404, a broken zip) is left out of the file log, and this is how it gets asked for again. With nothing
    landed, it is the newest ``lookback`` files.
    """
    landed = set(landed)
    stamps = [ts for ts in (_parse_ts(m.group(1)) for m in map(FILE_RE.fullmatch, landed) if m) if ts]
    start = max(stamps) - STEP * lookback if stamps else newest - STEP * (lookback - 1)
    return [n for n in since_file_names(start, newest) if n not in landed]


def read_zip_text(data: bytes) -> str:
    """Text of the one member of a GKG zip, decoded in memory (nothing is extracted to disk).

    Raises ``zipfile.BadZipFile`` for a corrupt zip, ``ValueError`` for an empty or oversized one, and
    ``zlib.error``, ``EOFError`` or ``NotImplementedError`` when the member's compressed data cannot be read.
    ``UNREADABLE`` names them all.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        member = next((i for i in zf.infolist() if not i.is_dir()), None)
        if member is None:
            raise ValueError("empty zip")
        if member.file_size > 200 * 1024 * 1024:
            raise ValueError(f"{member.filename}: unexpectedly large")
        return zf.read(member).decode("utf-8", errors="replace")


# What reading one zip can raise. A file that raises any of these is skipped, not fatal: a resume run reads oldest
# first, so a file that stopped the run would stop every later run at the same place (#1682).
UNREADABLE = (zipfile.BadZipFile, ValueError, zlib.error, EOFError, NotImplementedError)


# --- landing -----------------------------------------------------------------------------

def item_rows(kept: list[KeptItem], file_name: str) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    """``(item rows, link rows)`` for ``store`` upserts, one item per URL within the file."""
    from psycopg2.extras import Json

    items: dict[str, tuple[Any, ...]] = {}
    link_rows: dict[str, tuple[Any, ...]] = {}
    merged: dict[str, KeptItem] = {}
    for k in kept:
        iid = store.news_item_id(SOURCE, k.row.url)
        if iid in merged:
            merged[iid].query_ids = sorted(set(merged[iid].query_ids) | set(k.query_ids))
            merged[iid].row.embeds = sorted(set(merged[iid].row.embeds) | set(k.row.embeds))
        else:
            merged[iid] = k
    for iid, k in merged.items():
        r = k.row
        items[iid] = (iid, SOURCE, "article", None, r.url, r.title or None, r.source_name or None,
                      r.published_at, None, None, None, None, Json(raw_for(k, file_name)))
        for url in r.embeds:
            kind, vid = links.classify_link(url)
            lid = store.news_item_link_id(iid, url)
            link_rows[lid] = (lid, iid, url, links.host_of(url) or None, kind, None, vid)
    return list(items.values()), list(link_rows.values())


class GdeltUnavailable(RuntimeError):
    """GDELT refused, answered an error, or could not be reached twice. The run stops; landed files stay landed."""


def stop_if_blocked(resp: Any, what: str) -> None:
    """A 403 or 429 means stop: raise, never retry around it."""
    if resp.status_code in (403, 429):
        raise GdeltUnavailable(f"GDELT answered HTTP {resp.status_code} for {what}; stopping, not retrying")


def stop_unless_ok(resp: Any, what: str) -> None:
    """Stop on a refusal (403, 429) and on any other error status, such as a 500."""
    stop_if_blocked(resp, what)
    if resp.status_code >= 400:
        raise GdeltUnavailable(f"GDELT answered HTTP {resp.status_code} for {what}; stopping")


def get_with_retry(
    fetcher: Any,
    url: str,
    *,
    what: str,
    retries: int = 1,
    pause: float = 10.0,
    sleep: Callable[[float], None] | None = None,
) -> Any:
    """``fetcher.get(url)``, tried again after ``pause`` seconds when the connection drops or times out.

    GDELT's file server closes a reused connection now and then (#1684). That is not a refusal, so one more try
    is fair. A response of any status is returned as it is: a 403 or 429 is never retried. Nothing else is
    retried either: ``PoliteFetcher`` raises ``PermissionError`` when robots.txt disallows the URL or could not be
    read (it then stays out of the host), and that ends the run.
    """
    for attempt in range(retries + 1):
        try:
            return fetcher.get(url)
        except PermissionError as exc:
            raise GdeltUnavailable(f"{exc}; stopping") from exc
        except httpx.TransportError as exc:
            if attempt == retries:
                raise GdeltUnavailable(
                    f"GDELT unreachable for {what} after {retries + 1} tries ({type(exc).__name__}); stopping"
                ) from exc
            logger.warning("{}: {}; trying once more in {:.0f}s", what, type(exc).__name__, pause)
            (sleep or time.sleep)(pause)  # looked up at call time, so a test can replace time.sleep
        except httpx.HTTPError as exc:  # not a dropped connection (too many redirects, a bad URL): no retry
            raise GdeltUnavailable(f"GDELT request for {what} failed ({type(exc).__name__}); stopping") from exc
    raise AssertionError("unreachable")  # pragma: no cover


def fetch_file(
    fetcher: Any, name: str, *, pause: float = 10.0, sleep: Callable[[float], None] | None = None
) -> bytes | None:
    """The zip bytes, or None when GDELT has no such file (404). Any other error status stops the run."""
    resp = get_with_retry(fetcher, BASE_URL + name, what=name, pause=pause, sleep=sleep)
    if resp.status_code == 404:
        logger.warning("{} not published; skipping", name)
        return None
    stop_unless_ok(resp, name)
    return resp.content


def limit_files(names: list[str], max_files: int, *, from_start: bool) -> list[str]:
    """At most ``max_files`` names (0 = all): the oldest for ``--since`` and ``--resume``, the newest for ``--last``."""
    if max_files <= 0:
        return names
    return names[:max_files] if from_start else names[-max_files:]


def run(
    names: list[str],
    *,
    fetcher: Any,
    patterns: dict[str, re.Pattern[str]],
    conn: Any = None,
    dry_run: bool = False,
) -> dict[str, int]:
    """Read each file and land its kept rows. ``dry_run`` makes no database call."""
    done: set[str] = set()
    if not dry_run:
        store.create_tables(conn)
        done = store.processed_files(conn)
    totals = {"files": 0, "rows_seen": 0, "rows_kept": 0, "skipped": 0, "unreadable": 0}
    for name in names:
        if name in done:
            logger.info("{} already landed; skipping", name)
            totals["skipped"] += 1
            continue
        data = fetch_file(fetcher, name)
        if data is None:
            continue
        try:
            text = read_zip_text(data)
        except UNREADABLE as exc:
            # not recorded in the file log, so a later run reads it again
            logger.warning("{} unreadable ({}); skipping", name, exc)
            totals["unreadable"] += 1
            continue
        seen, kept = parse_text(text, patterns)
        if not dry_run:
            items, link_rows = item_rows(kept, name)
            store.upsert_items(conn, items)
            store.upsert_links(conn, link_rows)
            store.record_file(conn, name, seen, len(kept))
            conn.commit()
        totals["files"] += 1
        totals["rows_seen"] += seen
        totals["rows_kept"] += len(kept)
        logger.info("{}: {:,} rows seen, {:,} kept", name, seen, len(kept))
    logger.success("{:,} files read ({} skipped, {} unreadable): {:,} rows seen, {:,} kept{}", totals["files"],
                   totals["skipped"], totals["unreadable"], totals["rows_seen"], totals["rows_kept"],
                   " (dry run, nothing written)" if dry_run else "")
    return totals


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Land news items from GDELT bulk GKG files.")
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--last", type=int, metavar="N", help="The most recent N files.")
    which.add_argument("--since", metavar="YYYYMMDDHHMMSS", help="Every file from this UTC time to the newest.")
    which.add_argument("--resume", action="store_true",
                       help="Every file not landed yet, from one day before the newest landed file (the nightly run).")
    parser.add_argument("--max-files", type=int, default=None,
                        help=f"Read at most this many files; 0 = no limit (default: {RESUME_MAX_FILES} for --resume, "
                             "no limit otherwise).")
    parser.add_argument("--lag-files", type=int, default=DEFAULT_LAG_FILES, metavar="N",
                        help="Stop this many files behind the newest GDELT lists (default: %(default)s, one hour): "
                             "a file is listed before it can be fetched.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Read and count, but write nothing (--resume still reads the file log).")
    parser.add_argument("--topics-seed", default="", help="curated_topics.csv (default: the dbt seed).")
    parser.add_argument("--dsn", default="", help="Postgres URL (default: local warehouse).")
    parser.add_argument("--min-interval", type=float, default=3.0, help="Seconds between requests.")
    args = parser.parse_args(argv)
    if args.last is not None and args.last < 1:
        parser.error("--last must be at least 1")
    if args.lag_files < 0:
        parser.error("--lag-files cannot be negative")
    if args.max_files is not None and args.max_files < 0:
        parser.error("--max-files cannot be negative (0 means no limit)")
    max_files = args.max_files if args.max_files is not None else (RESUME_MAX_FILES if args.resume else 0)
    since: datetime | None = None
    if args.since:
        since = _parse_ts(args.since)
        if since is None:
            parser.error("--since must look like YYYYMMDDHHMMSS")

    from ingestion.data_centers.community_events import PoliteFetcher
    from ingestion.news import USER_AGENT

    patterns = keyword_regex(load_topics(Path(args.topics_seed) if args.topics_seed else None))
    client = httpx.Client(timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    fetcher = PoliteFetcher(min_interval=args.min_interval, client=client)
    conn = None
    try:
        listing = get_with_retry(fetcher, LASTUPDATE_URL, what="lastupdate.txt")
        stop_unless_ok(listing, "lastupdate.txt")
        try:
            newest = newest_from_lastupdate(listing.text) - STEP * args.lag_files
        except ValueError as exc:  # an error page or an empty answer in place of the listing
            raise GdeltUnavailable(f"GDELT's lastupdate.txt lists no GKG file ({exc}); stopping") from exc
        if args.resume or not args.dry_run:
            conn = store.connect(args.dsn or None)
        if args.resume:
            if not args.dry_run:
                store.create_tables(conn)  # a first run has no file log to read yet
            names = resume_file_names(store.processed_files(conn), newest)
        elif args.last:
            names = last_file_names(newest, args.last)
        else:
            names = since_file_names(since, newest)  # type: ignore[arg-type]
        wanted = len(names)
        names = limit_files(names, max_files, from_start=not args.last)
        logger.info("{} file(s) from {} to {}", len(names), names[0] if names else "-", names[-1] if names else "-")
        if wanted > len(names):
            logger.warning("{} file(s) left unread by --max-files {}; the next --resume run reads on from there",
                           wanted - len(names), max_files)
        run(names, fetcher=fetcher, patterns=patterns, conn=None if args.dry_run else conn, dry_run=args.dry_run)
    except GdeltUnavailable as exc:
        # every file read before this one is already committed; a re-run skips them
        logger.error("{}", exc)
        return 2
    finally:
        if conn is not None:
            conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
