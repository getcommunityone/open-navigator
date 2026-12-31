"""Catalog archive.org's Community Media meeting items into bronze (#4740).

Reads item metadata only, through archive.org's public scrape API
(https://archive.org/services/search/v1/scrape, cursor paging). It downloads no media.

Rules kept (AGENTS.md, "Privacy and data ethics" -> Scraping, and "Big jobs"):
- identify as ``open-navigator`` (``core_lib.http.USER_AGENT``);
- one request at a time, at least ``--min-interval`` seconds apart;
- a 403 or 429 means stop (``ArchiveBlocked``), never retry harder;
- a dropped connection, a truncated body or a 5xx is retried after a pause (30 s, 60 s, 120 s, 240 s; five tries in
  all), then the run stops (``ArchiveUnavailable``) with the cursor to resume from;
- dry run by default: ``--apply`` is needed to write ``bronze.bronze_internet_archive_item``.

With ``--apply`` the cursor of the next page is saved after every written page (``--resume-file``, by default under
``data/cache/internet_archive/``), so a stopped run carries on where it left off. ``--cursor`` overrides the file and
``--fresh`` ignores it.

The scrape API lists ``format`` names and ``item_size`` but not per-file names or sizes, so ``mp3_file`` and
``mp3_bytes`` stay NULL here: the per-item metadata API is one call per item (about 594,000 calls, 7 days at one a
second), so they are filled later only for the items chosen for transcription, best first. ``formats`` records whether
an item holds an MP3 or captions (SubRip / WebVTT) so that step can choose what to fetch.

``description`` is the uploader's text, stored as the source gave it (#5717). It often links the meeting's agenda or
minutes (``ingestion.internet_archive.meeting_links`` picks those out). A later read with no description never replaces
a held one. ``--fill-descriptions`` gives the items we already hold their descriptions without re-reading the whole
collection: it searches for items whose description mentions an agenda or minutes and updates only those rows. It adds
no rows.

The scrape API can answer one query with an earlier query's result (seen on 30 December 2026 for small pages with the
same ``fields`` and ``count``), so every read checks that each page holds what it asked for and stops
(``ArchiveWrongAnswer``, exit 5) before writing anything from a page that doesn't: the words searched for with
``--fill-descriptions``, else the collection, the date and the date added (#5728).

Run: ``python -m ingestion.internet_archive.catalog --collection community_media --since 2025-01-01 --limit 0 --apply``
Fill: add ``--fill-descriptions`` to the same command.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

SCRAPE_URL = "https://archive.org/services/search/v1/scrape"
FIELDS = "identifier,title,date,creator,subject,collection,item_size,files_count,format,publicdate,description"
# What --fill-descriptions asks for, and the words it searches the description for.
DESCRIPTION_FIELDS = "identifier,description"
DESCRIPTION_WORDS = ("agenda", "minutes")
DESCRIPTION_CLAUSE = f"description:({' OR '.join(DESCRIPTION_WORDS)})"
# A page of search results must mention a searched word at least this often, else it answers some other query.
MIN_MENTION_SHARE = 0.9
# A page of the catalog read may hold this share of items outside the query (an odd record), else it answers another one.
MAX_MISFIT_SHARE = 0.01
MAX_COUNT = 10_000
MIN_COUNT = 100  # the scrape API refuses a smaller page
TABLE = "bronze.bronze_internet_archive_item"
# Pauses before the 2nd..5th try of a request that failed for a transient reason.
RETRY_DELAYS: tuple[float, ...] = (30.0, 60.0, 120.0, 240.0)

# A YouTube id is exactly 11 characters of [A-Za-z0-9_-]; archive.org's YouTube mirrors end the identifier with one
# ("<prefix>-<title>-<id>").
_YT_TAIL_RE = re.compile(r"-([A-Za-z0-9_-]{11})$")
# Titles also end in 11 characters after a hyphen ("Tiger_Talk_-_March_2025", "swearing-in-ceremony",
# "Board-02-18-2025a", "Albertville"). The tail is read as words, split on "_" and "-": when every piece is a number
# ("2025", "2nd", "540p"), a short abbreviation ("CT", "LIVE"), a sayable word in one case or Capitalized, or CamelCase
# words ("WaterRights"), it is a title, not an id. Random ids almost always hold a piece that fails ("7U", "quinVUS",
# "x5", "Rmj"). Measured on the 593,930 items of 2025-2026 (19 Dec 2026): about 20 real ids that read as words
# ("ajgdjagzkys", "UhtKhiuiSyg") are missed, and the date and title tails are dropped.
_VOWEL_RE = re.compile(r"[aeiouyAEIOUY]")
_FIVE_CONSONANTS_RE = re.compile(r"[b-df-hj-np-tv-xzB-DF-HJ-NP-TV-XZ]{5}")
_NUMBER_RE = re.compile(r"\d+[a-z]{0,2}")
_ABBREV_RE = re.compile(r"[A-Z]{1,5}")
_ONE_CASE_WORD_RE = re.compile(r"[a-z]+|[A-Z][a-z]+|[A-Z]+")
_CAMEL_RE = re.compile(r"(?:[A-Z][a-z]{2,})+")
_CAMEL_PART_RE = re.compile(r"[A-Z][a-z]+")


class ArchiveBlocked(RuntimeError):
    """archive.org answered 403 or 429: we stop at once (AGENTS.md, Scraping)."""

    def __init__(self, message: str, cursor: str | None = None) -> None:
        super().__init__(message)
        self.cursor = cursor


class ArchiveUnavailable(RuntimeError):
    """A transient failure (dropped connection, truncated body, 5xx) outlasted every retry."""

    def __init__(self, message: str, cursor: str | None = None) -> None:
        super().__init__(message)
        self.cursor = cursor


class ArchiveWrongAnswer(RuntimeError):
    """A page doesn't hold what the query asked for, so nothing from it is written."""

    def __init__(self, message: str, cursor: str | None = None) -> None:
        super().__init__(message)
        self.cursor = cursor


@dataclass(frozen=True)
class ItemRow:
    identifier: str
    title: str | None
    meeting_date: date | None
    creator: str | None
    subjects: list[str]
    youtube_video_id: str | None
    mp3_file: str | None
    mp3_bytes: int | None
    collections: list[str]
    formats: list[str]
    item_bytes: int | None
    files_count: int | None
    fetched_at: datetime
    description: str | None = None


@dataclass(frozen=True)
class Page:
    """One scrape-API page: ``cursor`` requested it, ``next_cursor`` follows (None on the last page).

    ``total`` is what archive.org counts from ``cursor`` on, not the whole query.
    """

    items: list[dict[str, Any]]
    cursor: str | None
    next_cursor: str | None
    total: int | None


COLUMNS = (
    "identifier",
    "title",
    "meeting_date",
    "creator",
    "subjects",
    "youtube_video_id",
    "mp3_file",
    "mp3_bytes",
    "collections",
    "formats",
    "item_bytes",
    "files_count",
    "fetched_at",
    "description",
)
# A read that finds no value here keeps the one we hold.
KEEP_WHEN_NULL = frozenset({"description"})

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    identifier text PRIMARY KEY,
    title text,
    meeting_date date,
    creator text,
    subjects text[] NOT NULL DEFAULT '{{}}',
    youtube_video_id text,
    mp3_file text,
    mp3_bytes bigint,
    collections text[] NOT NULL DEFAULT '{{}}',
    formats text[] NOT NULL DEFAULT '{{}}',
    item_bytes bigint,
    files_count integer,
    fetched_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS description text;
CREATE INDEX IF NOT EXISTS bronze_internet_archive_item_youtube_video_id_idx
    ON {TABLE} (youtube_video_id) WHERE youtube_video_id IS NOT NULL;
"""



def _on_conflict_value(column: str) -> str:
    if column in KEEP_WHEN_NULL:
        return f"COALESCE(EXCLUDED.{column}, {TABLE.split('.')[1]}.{column})"
    return f"EXCLUDED.{column}"


UPSERT_SQL = (
    f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES %s "
    "ON CONFLICT (identifier) DO UPDATE SET "
    + ", ".join(f"{c} = {_on_conflict_value(c)}" for c in COLUMNS if c != "identifier")
)

# Only rows we already hold, and only their description.
FILL_DESCRIPTIONS_SQL = (
    f"UPDATE {TABLE} AS held SET description = found.description "
    "FROM (VALUES %s) AS found (identifier, description) "
    "WHERE held.identifier = found.identifier AND held.description IS DISTINCT FROM found.description "
    "RETURNING held.identifier"
)


# --- parsing -------------------------------------------------------------------------------------------------------


def _sayable(part: str) -> bool:
    return len(part) <= 2 or (
        bool(_VOWEL_RE.search(part)) and not _FIVE_CONSONANTS_RE.search(part)
    )


def _is_word(piece: str) -> bool:
    if _NUMBER_RE.fullmatch(piece) or _ABBREV_RE.fullmatch(piece):
        return True
    if _ONE_CASE_WORD_RE.fullmatch(piece):
        return _sayable(piece)
    if _CAMEL_RE.fullmatch(piece):
        return all(_sayable(p) for p in _CAMEL_PART_RE.findall(piece))
    return False


def _reads_as_words(tail: str) -> bool:
    return all(_is_word(p) for p in re.split(r"[_-]", tail) if p)


def youtube_id_from_identifier(identifier: str | None) -> str | None:
    """The YouTube id an archive.org mirror puts at the end of its identifier, else None."""
    if not identifier:
        return None
    m = _YT_TAIL_RE.search(identifier)
    if not m:
        return None
    cand = m.group(1)
    return None if _reads_as_words(cand) else cand


def build_query(
    collection: str,
    since: date | None,
    mediatype: str | None = "movies",
    added_since: date | None = None,
) -> str:
    q = f"collection:{collection}"
    if mediatype:
        q += f" AND mediatype:{mediatype}"
    if since:
        q += f" AND date:[{since.isoformat()} TO 9999-12-31]"
    if added_since:
        q += f" AND publicdate:[{added_since.isoformat()} TO 9999-12-31]"
    return q


def _as_list(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    return [str(x) for x in v if x is not None]


def _to_int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


_US_EASTERN = ZoneInfo("America/New_York")


def _to_date(v: Any) -> date | None:
    """Parse an archive.org date; convert non-midnight timezone-aware timestamps to US Eastern (#5339).

    Archive.org encodes date-only values as ``YYYY-MM-DDT00:00:00Z``, so midnight UTC keeps its calendar date.
    """
    if not v:
        return None
    text = str(v).strip()
    if "T" in text or " " in text:
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is not None and (dt.hour, dt.minute, dt.second, dt.microsecond) != (0, 0, 0, 0):
                return dt.astimezone(_US_EASTERN).date()
            return dt.date()
        except ValueError:
            pass
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _description(v: Any) -> str | None:
    """The description as uploaded (several values are joined by line breaks); None when there is none."""
    text = "\n".join(_as_list(v)).replace("\x00", "").strip()
    return text or None


def mentions_agenda_or_minutes(text: str | None) -> bool:
    lowered = (text or "").lower()
    return any(word in lowered for word in DESCRIPTION_WORDS)


def parse_item(
    raw: dict[str, Any], fetched_at: datetime | None = None
) -> ItemRow | None:
    """One scrape-API item to a bronze row; None when it has no identifier."""
    ident = raw.get("identifier")
    if not ident:
        return None
    creator = raw.get("creator")
    if isinstance(creator, list):
        creator = "; ".join(str(c) for c in creator)
    title = raw.get("title")
    if isinstance(title, list):
        title = " ".join(str(t) for t in title)
    return ItemRow(
        identifier=str(ident),
        title=str(title).strip() if title else None,
        meeting_date=_to_date(raw.get("date")),
        creator=str(creator).strip() if creator else None,
        subjects=_as_list(raw.get("subject")),
        youtube_video_id=youtube_id_from_identifier(str(ident)),
        mp3_file=None,
        mp3_bytes=None,
        collections=_as_list(raw.get("collection")),
        formats=_as_list(raw.get("format")),
        item_bytes=_to_int(raw.get("item_size")),
        files_count=_to_int(raw.get("files_count")),
        fetched_at=fetched_at or datetime.now(UTC),
        description=_description(raw.get("description")),
    )


# --- fetching ------------------------------------------------------------------------------------------------------


def fetch_page(
    client: httpx.Client,
    params: dict[str, Any],
    cursor: str | None,
    retry_delays: Sequence[float] = RETRY_DELAYS,
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """GET one scrape page. 403/429 stop at once; transient failures are retried after ``retry_delays``."""
    sleep = sleep or time.sleep
    tries = len(retry_delays) + 1
    for attempt in range(1, tries + 1):
        try:
            resp = client.get(SCRAPE_URL, params=params)
            if resp.status_code in (403, 429):
                raise ArchiveBlocked(
                    f"archive.org answered {resp.status_code}; stopping", cursor
                )
            if resp.status_code >= 500:
                raise httpx.HTTPStatusError(
                    f"server error {resp.status_code}",
                    request=resp.request,
                    response=resp,
                )
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict):
                raise TypeError(f"unexpected body type {type(data).__name__}")
            return data
        except ArchiveBlocked:
            raise
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500:
                raise
            reason = str(exc)
        except (
            httpx.TransportError,
            ValueError,
        ) as exc:  # dropped connection, incomplete read, truncated JSON
            reason = f"{type(exc).__name__}: {exc}"
        if attempt == tries:
            raise ArchiveUnavailable(f"gave up after {tries} tries ({reason})", cursor)
        delay = retry_delays[attempt - 1]
        logger.warning(
            "try {}/{} failed ({}); retrying in {:.0f}s", attempt, tries, reason, delay
        )
        sleep(delay)
    raise AssertionError("unreachable")  # pragma: no cover


def iter_pages(
    client: httpx.Client,
    query: str,
    count: int = MAX_COUNT,
    min_interval: float = 2.0,
    cursor: str | None = None,
    sleep: Callable[[float], None] | None = None,
    retry_delays: Sequence[float] = RETRY_DELAYS,
    fields: str = FIELDS,
) -> Iterator[Page]:
    """Yield the pages of ``query`` from ``cursor`` on. One request at a time, paused between requests."""
    sleep = sleep or time.sleep
    first = True
    while True:
        if not first:
            sleep(min_interval)
        first = False
        params: dict[str, Any] = {"q": query, "fields": fields, "count": count}
        if cursor:
            params["cursor"] = cursor
        data = fetch_page(client, params, cursor, retry_delays, sleep)
        next_cursor = data.get("cursor") or None
        yield Page(
            data.get("items") or [], cursor, next_cursor, _to_int(data.get("total"))
        )
        if not next_cursor:
            return
        cursor = next_cursor


# --- resume file ---------------------------------------------------------------------------------------------------


def default_resume_file(
    collection: str,
    since: date | None,
    mediatype: str | None,
    fill_descriptions: bool = False,
) -> Path:
    from core_lib.paths import repo_root

    tag = "_".join(
        x
        for x in (
            collection,
            mediatype or "any",
            since.isoformat() if since else "all",
            "descriptions" if fill_descriptions else "",
        )
        if x
    )
    return (
        repo_root(__file__)
        / "data"
        / "cache"
        / "internet_archive"
        / f"catalog_resume_{tag}.json"
    )


def load_resume(path: Path, query: str) -> dict[str, Any] | None:
    """The saved state for ``query``, or None when there is none, it is for another query, or it finished."""
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("ignoring unreadable resume file {}: {}", path, exc)
        return None
    if state.get("query") != query:
        logger.warning(
            "resume file {} is for another query ({!r}); starting from the top",
            path,
            state.get("query"),
        )
        return None
    if state.get("completed_at") or not state.get("cursor"):
        return None
    return state


def save_resume(path: Path, query: str, cursor: str | None, items_written: int) -> None:
    """Write the cursor to resume from (None once the last page is written), atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat()
    state: dict[str, Any] = {
        "query": query,
        "cursor": cursor,
        "items_written": items_written,
        "updated_at": now,
    }
    if cursor is None:
        state["completed_at"] = now
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(path)


# --- database ------------------------------------------------------------------------------------------------------


def upsert(conn: Any, rows: list[ItemRow]) -> int:
    from psycopg2.extras import execute_values

    values = [tuple(getattr(r, c) for c in COLUMNS) for r in rows]
    with conn.cursor() as cur:
        execute_values(cur, UPSERT_SQL, values, page_size=2000)
    conn.commit()
    return len(rows)


def fill_descriptions(conn: Any, rows: list[ItemRow]) -> int:
    """Give held rows their descriptions; returns how many rows changed. Never adds a row, never writes a null."""
    values = [(r.identifier, r.description) for r in rows if r.description]
    if not values:
        return 0
    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        changed = execute_values(
            cur, FILL_DESCRIPTIONS_SQL, values, page_size=2000, fetch=True
        )
    conn.commit()
    return len(changed)


def check_answers_description_search(
    rows: list[ItemRow], cursor: str | None = None
) -> None:
    """Raise when a page of the description search doesn't mention what we searched for."""
    if not rows:
        return
    hits = sum(mentions_agenda_or_minutes(r.description) for r in rows)
    if hits < MIN_MENTION_SHARE * len(rows):
        raise ArchiveWrongAnswer(
            f"only {hits:,} of {len(rows):,} descriptions on this page mention "
            f"{' or '.join(DESCRIPTION_WORDS)}: archive.org answered a different query; "
            "try again later or with another --count",
            cursor,
        )


def _earlier(value: Any, day: date) -> bool:
    """Whether an archive.org date is before ``day``; a missing one, or one that isn't a full date, never is."""
    try:
        return date.fromisoformat(str(value or "")[:10]) < day
    except ValueError:
        return False


def check_answers_query(
    items: list[dict[str, Any]],
    collection: str,
    since: date | None = None,
    added_since: date | None = None,
    cursor: str | None = None,
) -> None:
    """Raise when more than ``MAX_MISFIT_SHARE`` of a page's items are outside the query: another collection, dated
    before ``since`` or added before ``added_since``. A value the item doesn't have counts for nothing."""
    misfits = {
        "collection": sum(bool(_as_list(i.get("collection"))) and collection not in _as_list(i.get("collection")) for i in items),
        "date": sum(_earlier(i.get("date"), since) for i in items) if since else 0,
        "date added": sum(_earlier(i.get("publicdate"), added_since) for i in items) if added_since else 0,
    }  # fmt: skip
    what, most = max(misfits.items(), key=lambda kv: kv[1])
    if most > MAX_MISFIT_SHARE * len(items):
        raise ArchiveWrongAnswer(
            f"{most:,} of {len(items):,} items on this page don't fit the {what} asked for: archive.org answered a "
            "different query; try again later or with another --count",
            cursor,
        )


# --- CLI -----------------------------------------------------------------------------------------------------------


def run(
    args: argparse.Namespace, client: httpx.Client | None = None, conn: Any = None
) -> int:
    since = date.fromisoformat(args.since) if args.since else None
    mediatype = args.mediatype or None
    fill = args.fill_descriptions
    added_since = date.fromisoformat(args.added_since) if args.added_since else None
    query = build_query(args.collection, since, mediatype, added_since)
    if fill:
        query = f"{query} AND {DESCRIPTION_CLAUSE}"
    resume_path = (
        Path(args.resume_file)
        if args.resume_file
        else default_resume_file(args.collection, since, mediatype, fill)
    )
    cursor = args.cursor
    written = 0
    if cursor:
        logger.info("starting from --cursor {}", cursor[:24])
    elif args.apply and not args.fresh:
        state = load_resume(resume_path, query)
        if state:
            cursor = state["cursor"]
            written = int(state.get("items_written") or 0)
            logger.info(
                "resuming from {} ({:,} item(s) already written), cursor {}",
                resume_path,
                written,
                cursor[:24],
            )
    logger.info(
        "query: {} (count={}, interval={}s, apply={})",
        query,
        args.count,
        args.min_interval,
        args.apply,
    )

    own_conn = False
    if args.apply and conn is None:
        import psycopg2

        conn = psycopg2.connect(args.dsn)
        own_conn = True
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(DDL)
        conn.commit()

    own_client = client is None
    if client is None:
        client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=120.0, follow_redirects=True
        )
    seen = 0
    with_description = 0
    started = time.monotonic()
    last_cursor = cursor
    try:
        for page in iter_pages(
            client,
            query,
            args.count,
            args.min_interval,
            cursor,
            retry_delays=args.retry_delays,
            fields=DESCRIPTION_FIELDS if fill else FIELDS,
        ):
            last_cursor = page.cursor
            rows = [r for r in (parse_item(i) for i in page.items) if r]
            if fill:
                check_answers_description_search(rows, page.cursor)
            else:
                check_answers_query(page.items, args.collection, since, added_since, page.cursor)
            truncated = bool(args.limit) and seen + len(rows) > args.limit
            if truncated:
                rows = rows[: args.limit - seen]
            seen += len(rows)
            with_description += sum(r.description is not None for r in rows)
            if conn is not None and rows:
                written += (fill_descriptions if fill else upsert)(conn, rows)
            # A cut page resumes from its own start (upserts are idempotent); a whole page from the next one.
            resume_cursor = page.cursor if truncated else page.next_cursor
            if args.apply:
                save_resume(resume_path, query, resume_cursor, written)
            last_cursor = resume_cursor
            logger.info(
                "page ok: {:,} read this run, {} left from this page on ({:,} written in all), {:.0f}s, next cursor {}",
                seen,
                f"{page.total:,}" if page.total is not None else "?",
                written,
                time.monotonic() - started,
                (resume_cursor or "-")[:24],
            )
            if args.limit and seen >= args.limit:
                break
    except (ArchiveBlocked, ArchiveUnavailable, ArchiveWrongAnswer) as exc:
        logger.error(
            "{}; resume with --cursor {} (also saved in {})",
            exc,
            exc.cursor or last_cursor,
            resume_path,
        )
        if isinstance(exc, ArchiveWrongAnswer):
            return 5
        return 3 if isinstance(exc, ArchiveBlocked) else 4
    finally:
        if own_client:
            client.close()
        if own_conn and conn is not None:
            conn.close()
    if args.apply and fill:
        logger.success(
            "Filled the description of {:,} held row(s) of {} in {:.0f}s ({:,} item(s) found)",
            written,
            TABLE,
            time.monotonic() - started,
            seen,
        )
    elif args.apply:
        logger.success(
            "Upserted {:,} item(s) into {} in {:.0f}s",
            written,
            TABLE,
            time.monotonic() - started,
        )
    else:
        logger.success(
            "Dry run: read {:,} item(s), {:,} with a description, in {:.0f}s; nothing written (use --apply)",
            seen,
            with_description,
            time.monotonic() - started,
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Catalog archive.org Community Media items into bronze (#4740)."
    )
    p.add_argument("--collection", default="community_media")
    p.add_argument(
        "--since", help="Only items dated on or after this day (YYYY-MM-DD)."
    )
    p.add_argument(
        "--added-since",
        help="Only items put on archive.org on or after this day (YYYY-MM-DD); the nightly run uses it.",
    )
    p.add_argument(
        "--mediatype",
        default="movies",
        help="archive.org mediatype ('' for any). Default movies.",
    )
    p.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Max items to read (0 = all). Default 100.",
    )
    p.add_argument(
        "--count", type=int, default=MAX_COUNT, help="Items per request (100-10000)."
    )
    p.add_argument(
        "--min-interval",
        type=float,
        default=2.0,
        help="Seconds between requests (at least 1; default 2).",
    )
    p.add_argument(
        "--cursor", help="Start from this scrape cursor (overrides the resume file)."
    )
    p.add_argument(
        "--resume-file",
        help="Where the next cursor is saved after each written page "
        "(default data/cache/internet_archive/catalog_resume_<collection>_<mediatype>_<since>.json).",
    )
    p.add_argument(
        "--fresh",
        action="store_true",
        help="Ignore the resume file and start from the top.",
    )
    p.add_argument(
        "--fill-descriptions",
        action="store_true",
        help="Only search items whose description mentions an agenda or minutes, and fill the description "
        "of those we already hold. Adds no rows.",
    )
    p.add_argument(
        "--apply", action="store_true", help=f"Upsert into {TABLE} (default: dry run)."
    )
    p.add_argument(
        "--dsn",
        default=os.getenv("OPEN_NAVIGATOR_DATABASE_URL")
        or os.getenv("LOCAL_DATABASE_URL"),
    )
    p.set_defaults(retry_delays=RETRY_DELAYS)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not MIN_COUNT <= args.count <= MAX_COUNT:
        logger.error("--count must be {}-{}", MIN_COUNT, MAX_COUNT)
        return 2
    if args.min_interval < 1.0:
        logger.error("--min-interval must be at least 1 second")
        return 2
    if args.limit < 0:
        logger.error("--limit must be 0 (all) or more")
        return 2
    if args.apply and not args.dsn:
        logger.error("--apply needs --dsn or OPEN_NAVIGATOR_DATABASE_URL")
        return 2
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
