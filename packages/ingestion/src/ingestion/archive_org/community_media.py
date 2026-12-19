"""Read towns' own meeting recordings and caption files from archive.org's ``community_media`` collection (#4754).

Three steps, each a sub-command of ``python -m ingestion.archive_org.community_media``:

- ``list``: load the collection's items (identifier, title, creator, date, addeddate) into
  ``bronze.bronze_archive_org_meeting_item``, from archive.org's scrape API (incrementally by ``addeddate``) or a
  local JSONL file.
- ``rank``: score each item's title, description and subjects against our topics (``curated_topics.csv``
  keywords) and civic questions (``curated_policy_questions.csv`` aliases). Priority 1 = a civic question,
  2 = a topic, 3 = the rest.
- ``fetch-captions``: best first (priority, then places we lack, then newest), read ``/metadata/<id>``, pick an
  ``.srt`` / ``.vtt`` (else an asr or transcript text file), download it and store it gzipped in
  ``bronze.bronze_archive_org_transcript``.

Rules for every request: one at a time, a User-Agent naming open-navigator, about 1 second apart, one retry on a
dropped connection, and the whole run STOPS on any 403 or 429. The uploader "OpenPublica" is never fetched (we load
Open Publica separately). Tables come from migration 135 in ``packages/hosting/scripts/neon/migrations``.

Usage (local warehouse; the DSN comes from OPEN_NAVIGATOR_DATABASE_URL / DATABASE_URL):
    python -m ingestion.archive_org.community_media list --jsonl items.jsonl
    python -m ingestion.archive_org.community_media list --since 2026-12-01
    python -m ingestion.archive_org.community_media rank
    python -m ingestion.archive_org.community_media fetch-captions --limit 20 --max-priority 1 --dry-run
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import html
import json
import re
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import httpx
from loguru import logger

COLLECTION = "community_media"
SCRAPE_URL = "https://archive.org/services/search/v1/scrape"
METADATA_URL = "https://archive.org/metadata/{identifier}"
DOWNLOAD_URL = "https://archive.org/download/{identifier}/{name}"
USER_AGENT = "open-navigator/1.0 (+https://github.com/getcommunityone/open-navigator; civic meeting research)"
MIN_INTERVAL_S = 1.0
EXCLUDED_CREATORS = frozenset(
    {"openpublica"}
)  # loaded separately (ingestion.openpublica)
MAX_CAPTION_BYTES = 20_000_000
SEEDS_DIR = Path(__file__).resolve().parents[5] / "dbt_project" / "seeds"
SKIPPED_TOPICS = frozenset({"Viral"})

_WORD = re.compile(r"[a-z0-9]+")
_TAG = re.compile(r"<[^>]+>")


class StopRun(RuntimeError):
    """archive.org answered 403 or 429: the run stops, nothing is retried harder."""


# ---------------------------------------------------------------- ranking


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(_WORD.findall(text.lower()))


def clean_text(value: Any) -> str:
    """Flatten a string or list to plain text (archive.org fields are either; descriptions hold HTML)."""
    if isinstance(value, list):
        value = " ".join(str(v) for v in value)
    return _TAG.sub(" ", html.unescape(str(value or "")))


@dataclass(frozen=True)
class Ranking:
    priority: int  # 1 civic question, 2 topic, 3 rest
    questions: tuple[str, ...] = ()
    topics: tuple[str, ...] = ()


class Ranker:
    """Fast token n-gram lookup: every keyword/alias is a token tuple, and each text is scanned once."""

    def __init__(
        self,
        topics: Iterable[tuple[str, Sequence[str]]],
        questions: Iterable[tuple[str, Sequence[str]]],
    ) -> None:
        self._phrases: dict[tuple[str, ...], set[tuple[str, str]]] = (
            collections.defaultdict(set)
        )
        for name, keywords in topics:
            for kw in keywords:
                if len(kw.strip()) >= 4 and (t := _tokens(kw)):
                    self._phrases[t].add(("t", name))
        for name, aliases in questions:
            for alias in aliases:
                if len(alias.strip()) >= 3 and (t := _tokens(alias)):
                    self._phrases[t].add(("q", name))
        self._max_n = max((len(p) for p in self._phrases), default=1)

    @classmethod
    def from_seeds(cls, seeds_dir: Path = SEEDS_DIR) -> Ranker:
        with (seeds_dir / "curated_topics.csv").open(newline="", encoding="utf-8") as f:
            topics = [
                (r["name"], r["keywords"].split("|"))
                for r in csv.DictReader(f)
                if r["name"] not in SKIPPED_TOPICS
            ]
        with (seeds_dir / "curated_policy_questions.csv").open(
            newline="", encoding="utf-8"
        ) as f:
            questions = [
                (r["canonical_text"], r["aliases"].split("|"))
                for r in csv.DictReader(f)
            ]
        return cls(topics, questions)

    def rank(self, text: str) -> Ranking:
        words = _tokens(text)
        found: set[tuple[str, str]] = set()
        for i in range(len(words)):
            for n in range(1, self._max_n + 1):
                gram = words[i : i + n]
                if len(gram) < n:
                    break
                if gram in self._phrases:
                    found |= self._phrases[gram]
        qs = tuple(sorted(n for k, n in found if k == "q"))
        ts = tuple(sorted(n for k, n in found if k == "t"))
        return Ranking(1 if qs else 2 if ts else 3, qs, ts)


# ---------------------------------------------------------------- caption choice

_CAPTION_EXT_ORDER = {"srt": 0, "vtt": 1}
_TEXT_HINT = re.compile(r"(asr|transcript|caption|subtitle)", re.IGNORECASE)


def choose_caption_file(files: Iterable[dict[str, Any]]) -> tuple[str, str] | None:
    """Pick (name, format) from an item's file list: an .srt, else a .vtt, else an asr/transcript text file."""
    best: tuple[tuple[int, int, str], str, str] | None = None
    for f in files:
        name = str(f.get("name") or "")
        if not name or name.endswith("/"):
            continue
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in _CAPTION_EXT_ORDER:
            rank = _CAPTION_EXT_ORDER[ext]
        elif (
            ext in ("txt", "json")
            and _TEXT_HINT.search(name)
            and not name.endswith(("_meta.txt", "_files.xml"))
        ):
            rank = 2 if ext == "txt" else 3
        else:
            continue
        # Prefer an original over a derivative, then the shortest (stable) name.
        derived = 1 if str(f.get("source", "")).lower() == "derivative" else 0
        key = (rank, derived, name)
        if best is None or key < best[0]:
            best = (key, name, "txt" if ext == "json" else ext)
    return (best[1], best[2]) if best else None


# ---------------------------------------------------------------- HTTP


class ArchiveClient:
    """One request at a time, ~1 s apart, one retry on a dropped connection, STOP on a 403 or 429."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        min_interval: float = MIN_INTERVAL_S,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=60,
            follow_redirects=True,
            transport=transport,
        )
        self._min_interval = min_interval
        self._sleep = sleep
        self._clock = clock
        self._last = float("-inf")
        self.requests = 0

    def close(self) -> None:
        self._http.close()

    def get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response:
        """GET once the interval has passed. Raises StopRun on 403/429; returns other responses to the caller."""
        for attempt in (1, 2):
            wait = self._min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
            self._last = self._clock()
            self.requests += 1
            try:
                resp = self._http.get(url, params=params)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                if attempt == 2:
                    raise
                logger.warning(
                    "Dropped connection on {}: {}; one retry", url, type(exc).__name__
                )
                continue
            if resp.status_code in (403, 429):
                raise StopRun(f"HTTP {resp.status_code} from {url}: stopping the run")
            return resp
        raise AssertionError("unreachable")


# ---------------------------------------------------------------- store


@dataclass
class Item:
    identifier: str
    creator: str | None = None
    title: str | None = None
    priority_class: int | None = None
    addeddate: str = ""


class Store(Protocol):
    def pending(self, limit: int | None, max_priority: int | None) -> list[Item]: ...
    def save_caption(
        self, identifier: str, name: str, fmt: str, text_gz: bytes, source_url: str
    ) -> None: ...
    def mark_no_caption(self, identifier: str) -> None: ...


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def item_row(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Normalise one scrape/JSONL record to a bronze row (None when it has no identifier)."""
    ident = raw.get("identifier")
    if not ident:
        return None
    creator = raw.get("creator")
    if isinstance(creator, list):
        creator = creator[0] if creator else None
    desc = clean_text(raw.get("description")).strip()
    subject = clean_text(raw.get("subject")).strip()
    if subject:
        desc = f"{desc}\nSubjects: {subject}".strip()
    return {
        "identifier": str(ident),
        "title": clean_text(raw.get("title")).strip() or None,
        "creator": str(creator).strip() if creator else None,
        "meeting_date": _parse_date(raw.get("date")),
        "addeddate": raw.get("addeddate") or None,
        "description": desc or None,
    }


class PgStore:
    """Postgres store over bronze.bronze_archive_org_* (tables come from migration 135)."""

    def __init__(self, places_csv: Path | None = None) -> None:
        from ingestion.pgutil import get_engine

        self.engine = get_engine()
        self.lacking_creators: set[str] | None = None
        self.mapped_creators: set[str] = set()
        if places_csv:
            self._load_places(places_csv)

    def _load_places(self, path: Path) -> None:
        self.lacking_creators, self.mapped_creators = set(), set()
        with path.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                for u in r["uploaders"].split(";"):
                    self.mapped_creators.add(u.strip())
                    if r.get("our_2025_26") == "0":
                        self.lacking_creators.add(u.strip())

    def latest_addeddate(self) -> str | None:
        from sqlalchemy import text

        with self.engine.connect() as c:
            v = c.execute(
                text(
                    "SELECT max(addeddate) FROM bronze.bronze_archive_org_meeting_item"
                )
            ).scalar()
        return v.strftime("%Y-%m-%dT%H:%M:%SZ") if v else None

    def upsert_items(self, rows: list[dict[str, Any]]) -> None:
        from sqlalchemy import text

        sql = text(
            """INSERT INTO bronze.bronze_archive_org_meeting_item
                   (identifier, title, creator, meeting_date, addeddate, description)
               VALUES (:identifier, :title, :creator, :meeting_date, :addeddate, :description)
               ON CONFLICT (identifier) DO UPDATE SET
                   title = EXCLUDED.title, creator = EXCLUDED.creator, meeting_date = EXCLUDED.meeting_date,
                   addeddate = EXCLUDED.addeddate,
                   description = COALESCE(EXCLUDED.description, bronze.bronze_archive_org_meeting_item.description)"""
        )
        with self.engine.begin() as c:
            c.execute(sql, rows)

    def unranked(self, rerank: bool) -> Iterator[dict[str, Any]]:
        from sqlalchemy import text

        where = "" if rerank else "WHERE priority_class IS NULL"
        with self.engine.connect().execution_options(stream_results=True) as c:
            yield from (
                dict(r._mapping)
                for r in c.execute(
                    text(
                        f"SELECT identifier, title, description FROM bronze.bronze_archive_org_meeting_item {where}"
                    )
                )
            )

    def save_ranks(self, rows: list[dict[str, Any]]) -> None:
        from sqlalchemy import text

        with self.engine.begin() as c:
            c.execute(
                text(
                    """UPDATE bronze.bronze_archive_org_meeting_item
                       SET priority_class = :priority, questions = :questions, topics = :topics
                       WHERE identifier = :identifier"""
                ),
                rows,
            )

    def pending(self, limit: int | None, max_priority: int | None) -> list[Item]:
        from sqlalchemy import text

        sql = """SELECT identifier, creator, title, priority_class, addeddate
                 FROM bronze.bronze_archive_org_meeting_item
                 WHERE has_caption IS NULL AND lower(coalesce(creator, '')) <> ALL(:excluded)
                   AND (CAST(:maxp AS smallint) IS NULL OR priority_class <= :maxp)"""
        with self.engine.connect() as c:
            rows = [
                Item(
                    r.identifier,
                    r.creator,
                    r.title,
                    r.priority_class,
                    str(r.addeddate or ""),
                )
                for r in c.execute(
                    text(sql),
                    {"excluded": sorted(EXCLUDED_CREATORS), "maxp": max_priority},
                )
            ]
        return order_items(rows, self.lacking_creators, self.mapped_creators, limit)

    def save_caption(
        self, identifier: str, name: str, fmt: str, text_gz: bytes, source_url: str
    ) -> None:
        from sqlalchemy import text

        with self.engine.begin() as c:
            c.execute(
                text(
                    """INSERT INTO bronze.bronze_archive_org_transcript (identifier, format, text_gz, source_url)
                       VALUES (:i, :f, :t, :u)
                       ON CONFLICT (identifier) DO UPDATE SET format = EXCLUDED.format, text_gz = EXCLUDED.text_gz,
                           source_url = EXCLUDED.source_url, fetched_at = now()"""
                ),
                {"i": identifier, "f": fmt, "t": text_gz, "u": source_url},
            )
            c.execute(
                text(
                    """UPDATE bronze.bronze_archive_org_meeting_item
                       SET has_caption = true, caption_file = :n, fetched_at = now() WHERE identifier = :i"""
                ),
                {"i": identifier, "n": name},
            )

    def mark_no_caption(self, identifier: str) -> None:
        from sqlalchemy import text

        with self.engine.begin() as c:
            c.execute(
                text(
                    "UPDATE bronze.bronze_archive_org_meeting_item SET has_caption = false, fetched_at = now()"
                    " WHERE identifier = :i"
                ),
                {"i": identifier},
            )


def order_items(
    items: list[Item],
    lacking: set[str] | None,
    mapped: set[str],
    limit: int | None,
) -> list[Item]:
    """Best first: priority (unranked last), then places we lack (unmapped or no 2025-26 meetings), then newest."""

    def key(it: Item) -> tuple[int, int]:
        lack = 1
        if lacking is not None:
            lack = 0 if (it.creator not in mapped or it.creator in lacking) else 1
        return (it.priority_class or 9, lack)

    newest_first = sorted(items, key=lambda it: it.addeddate, reverse=True)
    ordered = sorted(newest_first, key=key)  # stable: ties stay newest first
    return ordered[:limit] if limit else ordered


# ---------------------------------------------------------------- steps


def iter_scrape(client: ArchiveClient, since: str | None) -> Iterator[dict[str, Any]]:
    """Walk archive.org's scrape API (cursor paged), oldest addeddate first, from ``since`` on."""
    q = f"collection:{COLLECTION}"
    if since:
        q += f" AND addeddate:[{since} TO 2100-01-01T00:00:00Z]"
    params: dict[str, Any] = {
        "q": q,
        "fields": "identifier,title,creator,date,addeddate",
        "sorts": "addeddate asc",
        "count": 10000,
    }
    while True:
        data = client.get(SCRAPE_URL, params).json()
        yield from data.get("items", [])
        cursor = data.get("cursor")
        if not cursor or not data.get("items"):
            return
        params["cursor"] = cursor


def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def chunked(it: Iterable[Any], size: int) -> Iterator[list[Any]]:
    buf: list[Any] = []
    for x in it:
        buf.append(x)
        if len(buf) >= size:
            yield buf
            buf = []
    if buf:
        yield buf


def fetch_captions(
    store: Store,
    client: ArchiveClient,
    *,
    limit: int | None = None,
    max_priority: int | None = None,
    dry_run: bool = False,
    log_every: int = 25,
) -> dict[str, int]:
    """Read captions for the pending items, best first. Returns counts. Raises StopRun after saving what it has."""
    stats = {"planned": 0, "saved": 0, "no_caption": 0, "errors": 0}
    items = store.pending(limit, max_priority)
    stats["planned"] = len(items)
    if dry_run:
        for it in items:
            logger.info(
                "[dry-run] priority={} {} ({})",
                it.priority_class,
                it.identifier,
                it.creator,
            )
        return stats
    started = time.monotonic()
    done = 0
    for it in items:
        meta = client.get(METADATA_URL.format(identifier=quote(it.identifier, safe="")))
        done += 1
        if meta.status_code == 404:
            store.mark_no_caption(it.identifier)
            stats["no_caption"] += 1
            continue
        if meta.status_code != 200:
            logger.warning("{}: metadata HTTP {}", it.identifier, meta.status_code)
            stats["errors"] += 1
            continue
        choice = choose_caption_file(meta.json().get("files", []))
        if not choice:
            store.mark_no_caption(it.identifier)
            stats["no_caption"] += 1
            continue
        name, fmt = choice
        url = DOWNLOAD_URL.format(
            identifier=quote(it.identifier, safe=""), name=quote(name)
        )
        resp = client.get(url)
        if resp.status_code != 200 or len(resp.content) > MAX_CAPTION_BYTES:
            logger.warning(
                "{}: caption {} HTTP {} ({} bytes)",
                it.identifier,
                name,
                resp.status_code,
                len(resp.content),
            )
            stats["errors"] += 1
            continue
        store.save_caption(it.identifier, name, fmt, gzip.compress(resp.content), url)
        stats["saved"] += 1
        if done % log_every == 0:
            _log_rate(done, started, len(items))
    if done:
        _log_rate(done, started, len(items))
    logger.success("Captions: {}", stats)
    return stats


def _log_rate(done: int, started: float, total: int) -> None:
    hours = max(time.monotonic() - started, 1e-6) / 3600
    logger.info(
        "{:,}/{:,} items read, {:,.0f} items per hour", done, total, done / hours
    )


def rank_items(
    store: PgStore, ranker: Ranker, rerank: bool = False, dry_run: bool = False
) -> dict[int, int]:
    counts: dict[int, int] = collections.Counter()
    for batch in chunked(store.unranked(rerank), 5000):
        out = []
        for r in batch:
            rk = ranker.rank(f"{r['title'] or ''} {r['description'] or ''}")
            counts[rk.priority] += 1
            out.append(
                {
                    "identifier": r["identifier"],
                    "priority": rk.priority,
                    "questions": list(rk.questions),
                    "topics": list(rk.topics),
                }
            )
        if not dry_run:
            store.save_ranks(out)
    logger.success(
        "Ranked: priority 1={:,} 2={:,} 3={:,}", counts[1], counts[2], counts[3]
    )
    return dict(counts)


# ---------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ingestion.archive_org.community_media", description=__doc__.split("\n")[0]
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="load items from the scrape API or a local JSONL")
    ls.add_argument(
        "--jsonl",
        type=Path,
        help="local JSONL (identifier,title,creator,date,addeddate[,description,subject])",
    )
    ls.add_argument(
        "--since",
        help="only items added on/after this ISO date (default: the newest addeddate we hold)",
    )
    ls.add_argument("--limit", type=int, help="stop after this many items")
    ls.add_argument("--dry-run", action="store_true")
    rk = sub.add_parser(
        "rank", help="score items against our topics and civic questions"
    )
    rk.add_argument("--all", action="store_true", help="re-rank items already ranked")
    rk.add_argument("--dry-run", action="store_true")
    fc = sub.add_parser(
        "fetch-captions", help="read the caption file of the best items first"
    )
    fc.add_argument("--limit", type=int, default=20)
    fc.add_argument(
        "--max-priority",
        type=int,
        choices=(1, 2, 3),
        help="only items up to this priority class",
    )
    fc.add_argument(
        "--places-csv",
        type=Path,
        help="archive_org_places_vs_ours.csv, to put places we lack first",
    )
    fc.add_argument(
        "--dry-run", action="store_true", help="show the order; no requests, no writes"
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "list":
        store = PgStore()
        client = None
        if args.jsonl:
            source: Iterable[dict[str, Any]] = iter_jsonl(args.jsonl)
        else:
            client = ArchiveClient()
            source = iter_scrape(client, args.since or store.latest_addeddate())
        total = 0
        try:
            rows = (r for raw in source if (r := item_row(raw)))
            for batch in chunked(rows, 2000):
                if args.limit:
                    batch = batch[: max(args.limit - total, 0)]
                if not batch:
                    break
                if not args.dry_run:
                    store.upsert_items(batch)
                total += len(batch)
                logger.info(
                    "{:,} items {}", total, "seen" if args.dry_run else "loaded"
                )
                if args.limit and total >= args.limit:
                    break
        except StopRun as exc:
            logger.error("{}", exc)
            return 2
        finally:
            if client:
                client.close()
        logger.success("List: {:,} items", total)
        return 0
    if args.cmd == "rank":
        rank_items(
            PgStore(), Ranker.from_seeds(), rerank=args.all, dry_run=args.dry_run
        )
        return 0
    client = ArchiveClient()
    try:
        fetch_captions(
            PgStore(args.places_csv),
            client,
            limit=args.limit,
            max_priority=args.max_priority,
            dry_run=args.dry_run,
        )
    except StopRun as exc:
        logger.error("{}", exc)
        return 2
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
